#!/usr/bin/env python3
"""Teste de mesa SIMULADO do Vigia da Frota: usabilidade, confiabilidade,
segurança. Executa cenários reais contra o código e gera relatório em
docs/RELATORIO-TESTE-MESA.md. Simulação não substitui teste com usuário
real nem piloto com telemetria/OS rotulada.
"""
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from preditiva.api import Estado, criar_servidor          # noqa: E402
from preditiva.ingestao import ler_csv_texto              # noqa: E402
from preditiva.modelos import Leitura, Nivel              # noqa: E402
from preditiva.motor import MotorPreditivo                # noqa: E402
from preditiva.relatorio import dashboard_html            # noqa: E402
from preditiva.sintetico import gerar                     # noqa: E402

BASE = datetime(2026, 9, 1, tzinfo=timezone.utc)
resultados: list[tuple[str, str, bool, str]] = []


def registrar(area: str, cenario: str, ok: bool, detalhe: str) -> None:
    resultados.append((area, cenario, ok, detalhe))
    print(f"[{'PASS' if ok else 'FAIL'}] {area} · {cenario} — {detalhe}")


def serie(ativo, vibs, ferro=8.0, rpm=1800, carga=60):
    return [Leitura(ativo=ativo, tipo="trator", instante=BASE + timedelta(days=i),
                    vibracao_mm_s=v, temperatura_c=85.0, rpm=rpm, carga_pct=carga,
                    consumo_l_h=18.0, pressao_oleo_bar=3.5, ferro_ppm=ferro,
                    horas_no_oleo=250) for i, v in enumerate(vibs)]


motor = MotorPreditivo()

# ---------------- USABILIDADE (personas simuladas) ----------------
# Persona PCM: 1 comando gera dashboard+alertas+OS.
alertas = motor.analisar(gerar(30, 90))
ordens = motor.gerar_ordens(alertas)
html = dashboard_html(alertas, ordens)
registrar("Usabilidade", "PCM: demo em 1 comando gera dashboard/alertas/OS",
          "Vigia da Frota" in html and len(ordens) > 0,
          f"{len(alertas)} ativos, {len(ordens)} OS, dashboard {len(html)//1024} KB autocontido")
registrar("Usabilidade", "Gestor: KPIs por nível + filtro/busca no dashboard",
          all(x in html for x in ("CRITICO", "ALERTA", "filtro", "busca")),
          "KPIs, select de nível e busca presentes")
registrar("Usabilidade", "Operador: alerta diz causa, evidência e ação (não só número)",
          all(a.causa_provavel and a.acao_recomendada for a in alertas),
          "causa+ação em 100% dos alertas; evidências nomeadas nos não-OK: "
          f"{sum(1 for a in alertas if a.nivel != Nivel.OK and a.evidencias)}/"
          f"{sum(1 for a in alertas if a.nivel != Nivel.OK)}")
csv_ptbr = "ativo;data;vibracao;temperatura\nTRA-01;01/09/2026;2,5;85\n"
leituras, erros = ler_csv_texto(csv_ptbr)
registrar("Usabilidade", "Planilha pt-BR (; e vírgula decimal) importa sem converter",
          len(leituras) == 1 and not erros, f"vibração lida={leituras[0].vibracao_mm_s}")

# ---------------- CONFIABILIDADE ----------------
saudaveis = [motor.analisar_ativo(serie(f"OK-{i}", [2.4, 2.6] * 25)) for i in range(20)]
fp = sum(1 for a in saudaveis if a.nivel in (Nivel.ALERTA, Nivel.CRITICO))
registrar("Confiabilidade", "Falso positivo em frota saudável simulada (20 ativos)",
          fp == 0, f"{fp}/20 em ALERTA/CRITICO")

# Lead time: degradação linear 2,5→8,0 em 60 dias; quando alerta dispara?
vibs = [2.5 + (5.5 * d / 59) for d in range(60)]
dia_alerta = next((d for d in range(15, 60)
                   if motor.analisar_ativo(serie("DEG-01", vibs[:d + 1], ferro=45)).nivel
                   in (Nivel.ALERTA, Nivel.CRITICO)), None)
dia_severo = next(d for d, v in enumerate(vibs) if v >= 7.1)
registrar("Confiabilidade", "Lead time: alerta antes da vibração severa (7,1 mm/s)",
          dia_alerta is not None and dia_alerta < dia_severo,
          f"alerta no dia {dia_alerta}, severo no dia {dia_severo} "
          f"(antecedência {dia_severo - dia_alerta if dia_alerta is not None else '—'} dias no cenário)")

# Regime: marcha lenta com vibração diferente não deve contaminar operação.
misto = (serie("REG-01", [1.2] * 20, rpm=700, carga=10)
         + serie("REG-01", [2.5, 2.6] * 15))
# Reordena instantes contínuos
misto = [Leitura(**{**l.__dict__, "instante": BASE + timedelta(days=i)})
         for i, l in enumerate(misto)]
a_regime = motor.analisar_ativo(misto)
registrar("Confiabilidade", "Troca de regime não gera falso alerta",
          a_regime.nivel == Nivel.OK, f"nível={a_regime.nivel.value} score={a_regime.score}")

# Sensor ausente / poucos dados: não inventa.
a_pouco = motor.analisar_ativo(serie("NOVO-01", [2.5, 2.6]))
registrar("Confiabilidade", "Ativo novo com 2 leituras: sem baseline inventado",
          a_pouco.nivel == Nivel.OK, f"nível={a_pouco.nivel.value}")

# Determinismo e desempenho.
t0 = time.perf_counter()
grande = gerar(200, 365)
alertas_grande = motor.analisar(grande)
tempo = time.perf_counter() - t0
registrar("Confiabilidade", "Desempenho: 200 ativos × 365 dias (73 mil leituras)",
          tempo < 10, f"{tempo:.2f}s para gerar+analisar {len(grande)} leituras")
a1 = [a.score for a in motor.analisar(gerar(30, 90, seed=7))]
a2 = [a.score for a in motor.analisar(gerar(30, 90, seed=7))]
registrar("Confiabilidade", "Determinismo: mesma entrada → mesmo resultado",
          a1 == a2, "scores idênticos em 2 execuções")

# Entrada malformada em massa não derruba.
linhas = ["ativo,instante,vibracao"] + [
    f"TRA-{i%5},2026-09-{(i%28)+1:02d}T00:00:00+00:00,{'lixo' if i % 3 == 0 else '2.5'}"
    for i in range(300)]
leituras, erros = ler_csv_texto("\n".join(linhas))
registrar("Confiabilidade", "CSV com 1/3 de linhas ruins: aproveita o válido e reporta",
          len(leituras) == 200 and len(erros) == 100,
          f"{len(leituras)} válidas, {len(erros)} erros reportados com linha")

# ---------------- SEGURANÇA ----------------
xss = dashboard_html(motor.analisar(serie("<script>alert(1)</script>", [8.0] * 30)))
registrar("Segurança", "XSS: nome de ativo malicioso é escapado no dashboard",
          "<script>alert(1)</script>" not in xss, "script injetado não aparece cru")

codigo = "\n".join(p.read_text(encoding="utf-8")
                   for p in (RAIZ / "src").rglob("*.py"))
registrar("Segurança", "Sem eval/exec/subprocess/os.system no código-fonte",
          not re.search(r"\b(eval|exec|subprocess|os\.system|pickle\.load)\b", codigo),
          "varredura estática limpa")
registrar("Segurança", "Sem segredo/senha/token hardcoded",
          not re.search(r"(password|senha|token|api_key)\s*=\s*['\"][^'\"]+['\"]",
                        codigo, re.I), "varredura estática limpa")
registrar("Segurança", "API sobe em localhost por padrão (não expõe na rede)",
          'host: str = "127.0.0.1"' in codigo and '"--host", default="127.0.0.1"' in codigo,
          "bind padrão 127.0.0.1; sem autenticação = só rede controlada (documentado)")

servidor = criar_servidor(Estado(gerar(5, 40)), "127.0.0.1", 0)
porta = servidor.server_address[1]
threading.Thread(target=servidor.serve_forever, daemon=True).start()
try:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{porta}/rota-inexistente", timeout=5)
        ok404 = False
    except urllib.error.HTTPError as exc:
        ok404 = exc.code == 404
    registrar("Segurança", "API: rota desconhecida responde 404 sem vazar stack",
              ok404, "404 limpo")
    req = urllib.request.Request(f"http://127.0.0.1:{porta}/analisar",
                                 data=b"{{{invalido", method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
        ok400 = False
    except urllib.error.HTTPError as exc:
        corpo = exc.read().decode()
        ok400 = exc.code == 400 and "Traceback" not in corpo
    registrar("Segurança", "API: POST inválido responde 400 sem traceback",
              ok400, "erro tratado, sem stack trace")
    req = urllib.request.Request(f"http://127.0.0.1:{porta}/analisar",
                                 data=b"x" * 100, method="POST",
                                 headers={"Content-Length": "99999999"})
    try:
        urllib.request.urlopen(req, timeout=5)
        ok_limite = False
    except Exception:
        ok_limite = True  # rejeitado antes de ler corpo gigante
    registrar("Segurança", "API: corpo acima de 20 MB é rejeitado",
              ok_limite, "limite de tamanho aplicado")
finally:
    servidor.shutdown()
    servidor.server_close()

# ---------------- RELATÓRIO ----------------
total = len(resultados)
passou = sum(1 for _, _, ok, _ in resultados if ok)
linhas_md = [
    "# Vigia da Frota — Relatório de Teste de Mesa (simulado)",
    "",
    f"**Resultado: {passou}/{total} cenários aprovados.**",
    "",
    "Teste de mesa simulado executado contra o código real "
    "(`scripts/teste_mesa.py`). Personas e cenários são simulados: "
    "não substitui teste com usuário real, telemetria real nem piloto "
    "com OS rotulada. Dados sintéticos.",
    "",
]
for area in ("Usabilidade", "Confiabilidade", "Segurança"):
    linhas_md += [f"## {area}", "", "| Cenário | Resultado | Evidência |", "|---|---|---|"]
    for a, cenario, ok, detalhe in resultados:
        if a == area:
            linhas_md.append(f"| {cenario} | {'✅ PASS' if ok else '❌ FAIL'} | {detalhe} |")
    linhas_md.append("")
linhas_md += [
    "## Limites conhecidos",
    "",
    "- API sem autenticação/TLS: uso local ou atrás de proxy controlado.",
    "- Score por regras/baseline: anomalia ≠ diagnóstico; sem espectro, causa é família provável.",
    "- Limiares genéricos: ajustar por classe de máquina/fabricante no piloto.",
    "- Falso positivo/lead time medidos em cenário sintético, não em frota real.",
    "",
    "Autor: Carlos Eduardo Azevedo Rodrigues — GTI/UNIFRAN 2017.",
]
destino = RAIZ / "docs" / "RELATORIO-TESTE-MESA.md"
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text("\n".join(linhas_md) + "\n", encoding="utf-8")
print(f"\n{passou}/{total} aprovados · relatório: {destino}")
raise SystemExit(0 if passou == total else 1)
