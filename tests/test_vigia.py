"""Testes do Vigia da Frota (unittest, sem dependências)."""
import json
import sys
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from preditiva.api import Estado, criar_servidor
from preditiva.baseline import baseline_de, cusum_alta, ewma, inclinacao
from preditiva.ingestao import ler_csv_texto, ler_json_texto
from preditiva.modelos import Leitura, Nivel
from preditiva.motor import MotorPreditivo
from preditiva.oleo import avaliar_oleo, taxa_ppm_1000h
from preditiva.qualidade import classificar_regime, problemas_qualidade
from preditiva.relatorio import alertas_csv, dashboard_html
from preditiva.sintetico import gerar

BASE = datetime(2026, 9, 1, tzinfo=timezone.utc)


def serie(ativo="TRA-01", vibs=None, **kw):
    vibs = vibs or [2.5] * 30
    return [Leitura(ativo=ativo, tipo="trator", instante=BASE + timedelta(days=i),
                    vibracao_mm_s=v, temperatura_c=kw.get("temp", 85.0),
                    rpm=1800, carga_pct=60, consumo_l_h=18.0,
                    pressao_oleo_bar=kw.get("pressao", 3.5),
                    ferro_ppm=kw.get("ferro", 8.0), horas_no_oleo=250)
            for i, v in enumerate(vibs)]


class TestIngestao(unittest.TestCase):
    def test_csv_ptbr_ponto_e_virgula_e_virgula_decimal(self):
        csv = "ativo;tipo;data;vibracao;temperatura;ferro\nTRA-01;trator;01/09/2026;2,5;85;10\n"
        leituras, erros = ler_csv_texto(csv)
        self.assertEqual(erros, [])
        self.assertEqual(leituras[0].vibracao_mm_s, 2.5)

    def test_linha_invalida_nao_derruba_lote(self):
        csv = ("ativo,instante,vibracao\nTRA-01,2026-09-01T00:00:00+00:00,2.5\n"
               ",2026-09-02T00:00:00+00:00,9.9\nTRA-01,2026-09-03T00:00:00+00:00,abc\n")
        leituras, erros = ler_csv_texto(csv)
        self.assertEqual(len(leituras), 1)
        self.assertEqual(len(erros), 2)

    def test_json(self):
        leituras, erros = ler_json_texto(json.dumps(
            [{"ativo": "COL-01", "instante": "2026-09-01T00:00:00Z", "vibracao": 3.1}]))
        self.assertEqual((len(leituras), erros), (1, []))
        self.assertEqual(leituras[0].vibracao_mm_s, 3.1)

    def test_dia_sem_instante(self):
        leituras, _ = ler_csv_texto("ativo,dia,vibracao\nTRA-01,5,2.0\n")
        self.assertEqual(leituras[0].instante.day, 6)


class TestRegimeQualidade(unittest.TestCase):
    def test_regimes(self):
        mk = lambda **kw: Leitura(ativo="A", instante=BASE, **kw)
        self.assertEqual(classificar_regime(mk(rpm=0)), "parado")
        self.assertEqual(classificar_regime(mk(rpm=700, carga_pct=10)), "marcha_lenta")
        self.assertEqual(classificar_regime(mk(rpm=1800, carga_pct=90)), "carga_alta")
        self.assertEqual(classificar_regime(mk(rpm=1800, carga_pct=50)), "operacao")
        self.assertEqual(classificar_regime(mk()), "desconhecido")

    def test_sensor_travado_e_fora_de_faixa(self):
        leituras = serie(vibs=[2.5] * 10)
        self.assertTrue(any("travado" in p for p in problemas_qualidade(leituras)))
        leituras = serie(vibs=[999.0] * 3)
        self.assertTrue(any("fora da faixa" in p for p in problemas_qualidade(leituras)))

    def test_horimetro_retrocede(self):
        leituras = serie(vibs=[2.0, 2.1, 2.2])
        leituras = [Leitura(ativo="A", instante=BASE + timedelta(days=i), horas=h)
                    for i, h in enumerate([100, 110, 105])]
        self.assertTrue(any("horímetro" in p for p in problemas_qualidade(leituras)))


class TestBaseline(unittest.TestCase):
    def test_baseline_exige_minimo(self):
        self.assertIsNone(baseline_de([1, 2, 3], "x", "operacao"))
        base = baseline_de([2.0] * 10, "x", "operacao")
        self.assertIsNotNone(base)
        self.assertGreater(base.sigma, 0)  # MAD zero não explode

    def test_ewma_cusum_inclinacao(self):
        self.assertAlmostEqual(ewma([10.0]), 10.0)
        self.assertGreater(cusum_alta([5.0] * 10, 2.0, 0.5, 1.0), 5)
        self.assertAlmostEqual(inclinacao([1, 2, 3, 4]), 1.0)
        self.assertEqual(inclinacao([7]), 0.0)


class TestOleo(unittest.TestCase):
    def test_taxa(self):
        self.assertEqual(taxa_ppm_1000h(40, 250), 160)
        self.assertIsNone(taxa_ppm_1000h(40, None))

    def test_regras(self):
        leitura = Leitura(ativo="A", instante=BASE, ferro_ppm=40, horas_no_oleo=250,
                          silicio_ppm=40, viscosidade_desvio_pct=25, tan=5, tbn=4,
                          iso4406="21/19/16")
        regras = {e.regra for e in avaliar_oleo(leitura)}
        self.assertTrue({"oleo_ferro_taxa", "oleo_silicio", "oleo_viscosidade",
                         "oleo_tan_tbn", "oleo_particulas"} <= regras)


class TestMotor(unittest.TestCase):
    def setUp(self):
        self.motor = MotorPreditivo()

    def test_saudavel_ok(self):
        alerta = self.motor.analisar_ativo(serie(vibs=[2.4, 2.6] * 20))
        self.assertEqual(alerta.nivel, Nivel.OK)

    def test_degradacao_alerta_com_evidencia(self):
        vibs = [2.5] * 25 + [5.5] * 7
        alerta = self.motor.analisar_ativo(serie(vibs=vibs, ferro=60.0))
        self.assertIn(alerta.nivel, (Nivel.ALERTA, Nivel.CRITICO))
        self.assertTrue(alerta.evidencias)
        self.assertIn("rolamento", alerta.causa_provavel)
        # Score é soma das evidências (explicável), teto 100.
        self.assertLessEqual(alerta.score, 100)
        self.assertAlmostEqual(
            alerta.score, min(100, sum(e.contribuicao for e in alerta.evidencias)), places=1)

    def test_pressao_baixa(self):
        alerta = self.motor.analisar_ativo(serie(pressao=0.4))
        self.assertTrue(any(e.regra == "pressao_oleo_baixa" for e in alerta.evidencias))

    def test_ordens_so_para_nao_ok(self):
        alertas = self.motor.analisar(gerar(30, 90))
        ordens = self.motor.gerar_ordens(alertas)
        self.assertEqual(len(ordens), sum(1 for a in alertas if a.nivel != Nivel.OK))
        self.assertTrue(all(o.prazo_horas > 0 and o.numero.startswith("OS-") for o in ordens))

    def test_sintetico_deterministico_e_ordenado(self):
        a1 = self.motor.analisar(gerar(30, 90, seed=42))
        a2 = self.motor.analisar(gerar(30, 90, seed=42))
        self.assertEqual([a.score for a in a1], [a.score for a in a2])
        self.assertEqual(len(a1), 30)
        self.assertGreaterEqual(a1[0].score, a1[-1].score)

    def test_pico_isolado_nao_vira_alerta_nem_os(self):
        # Uma leitura absurda no fim, sem confirmação: aviso de sensor.
        alerta = self.motor.analisar_ativo(serie(vibs=[2.5] * 29 + [20.0]))
        self.assertEqual(alerta.nivel, Nivel.OK)
        self.assertTrue(any("salto brusco isolado" in p for p in alerta.qualidade))
        self.assertEqual(self.motor.gerar_ordens([alerta]), [])

    def test_pico_desconfirmado_nao_vira_os_no_dia_seguinte(self):
        # Pico no penúltimo dia + leitura normal: desconfirmado, sem OS.
        alerta = self.motor.analisar_ativo(serie(vibs=[2.5] * 28 + [20.0, 2.5]))
        self.assertEqual(alerta.nivel, Nivel.OK)
        self.assertEqual(self.motor.gerar_ordens([alerta]), [])
        self.assertTrue(any("desconfirmado" in p for p in alerta.qualidade))

    def test_pico_unico_moderado_nao_vira_os(self):
        alerta = self.motor.analisar_ativo(serie(vibs=[2.5] * 29 + [8.0]))
        self.assertEqual(alerta.nivel, Nivel.OK)
        self.assertEqual(self.motor.gerar_ordens([alerta]), [])

    def test_salto_sustentado_alerta(self):
        # Confirmado em leituras seguintes: é máquina, pontua.
        alerta = self.motor.analisar_ativo(serie(vibs=[2.5] * 27 + [20.0] * 3))
        self.assertIn(alerta.nivel, (Nivel.ALERTA, Nivel.CRITICO))

    def test_poucos_dados_nao_inventa_baseline(self):
        alerta = self.motor.analisar_ativo(serie(vibs=[2.5, 2.6]))
        self.assertEqual(alerta.nivel, Nivel.OK)


class TestRelatorioApi(unittest.TestCase):
    def test_dashboard_escapa_html(self):
        leituras = serie(ativo="<script>alert(1)</script>", vibs=[8.0] * 30)
        alertas = MotorPreditivo().analisar(leituras)
        html = dashboard_html(alertas)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("Vigia da Frota", html)
        self.assertIn("ativo,tipo,nivel", alertas_csv(alertas))

    def test_api_fluxo_completo(self):
        servidor = criar_servidor(Estado(gerar(10, 60)), "127.0.0.1", 0)
        porta = servidor.server_address[1]
        fio = threading.Thread(target=servidor.serve_forever, daemon=True)
        fio.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/saude", timeout=5) as r:
                saude = json.loads(r.read())
            self.assertTrue(saude["ok"])
            self.assertEqual(saude["ativos"], 10)
            corpo = b"ativo,instante,vibracao\nTRA-99,2026-09-01T00:00:00+00:00,8.5\n"
            req = urllib.request.Request(f"http://127.0.0.1:{porta}/analisar",
                                         data=corpo, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                resultado = json.loads(r.read())
            self.assertEqual(resultado["ativos"], 1)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(f"http://127.0.0.1:{porta}/nada", timeout=5)
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
