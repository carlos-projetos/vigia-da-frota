"""Motor do Vigia da Frota: baseline por regime → anomalia → diagnóstico → OS.

Score 0-100 explicável: cada ponto vem de uma Evidencia nomeada.
Limiares absolutos de vibração seguem faixas genéricas de severidade
(4,5 / 7,1 mm/s RMS) como ponto de partida — ajustar por classe de máquina
e fabricante no piloto. Não é certificação nem laudo.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone

from .baseline import baseline_de, cusum_alta, ewma, inclinacao
from .diagnostico import diagnosticar
from .modelos import Alerta, Evidencia, Leitura, Nivel, OrdemServico
from .oleo import avaliar_oleo
from .qualidade import aplicar_regime, indices_pico_isolado, problemas_qualidade

SENSORES = ("vibracao_mm_s", "temperatura_c", "consumo_l_h", "pressao_oleo_bar")


@dataclass
class Configuracao:
    janela_recente: int = 7        # leituras recentes avaliadas
    minimo_baseline: int = 8       # amostras p/ baseline confiável
    limiar_observar: float = 25.0
    limiar_alerta: float = 45.0
    limiar_critico: float = 70.0
    vibracao_alerta: float = 4.5   # mm/s RMS
    vibracao_critica: float = 7.1  # mm/s RMS
    temperatura_alerta: float = 98.0
    temperatura_critica: float = 105.0
    pressao_oleo_minima: float = 1.0  # bar, sob operação


class MotorPreditivo:
    def __init__(self, config: Configuracao | None = None):
        self.config = config or Configuracao()

    # ---------- análise por ativo ----------
    def analisar_ativo(self, leituras: list[Leitura]) -> Alerta:
        if not leituras:
            raise ValueError("ativo sem leituras")
        leituras = aplicar_regime(sorted(leituras, key=lambda l: l.instante))
        cfg = self.config
        recentes = leituras[-cfg.janela_recente:]
        historico = leituras[:-cfg.janela_recente] or leituras[:1]
        regime_atual = recentes[-1].regime or "desconhecido"
        evidencias: list[Evidencia] = []
        metricas: dict[str, float | None] = {}

        for campo in SENSORES:
            # Pico isolado (última leitura aguardando confirmação OU já
            # desconfirmado pela seguinte): aviso de sensor, fora de média,
            # baseline e CUSUM. Sustentado pontua normalmente.
            pares = [(l, l.valor(campo)) for l in leituras if l.valor(campo) is not None]
            isolados = indices_pico_isolado([v for _l, v in pares], campo)
            confirmadas = [l for i, (l, _v) in enumerate(pares) if i not in isolados]
            recentes_c = confirmadas[-cfg.janela_recente:]
            historico_c = confirmadas[:-cfg.janela_recente] or confirmadas[:1]
            valores_recentes = [l.valor(campo) for l in recentes_c]
            if not valores_recentes:
                metricas[campo] = None
                continue
            atual = statistics.fmean(valores_recentes)
            metricas[campo] = round(atual, 2)
            if campo == "pressao_oleo_bar":
                metricas["pressao_baixa_leituras"] = sum(
                    1 for v in valores_recentes if v < cfg.pressao_oleo_minima)
            # Baseline do mesmo regime; sem amostras, cai para o ativo todo.
            mesmo_regime = [l.valor(campo) for l in historico_c if l.regime == regime_atual]
            base = baseline_de(mesmo_regime, campo, regime_atual, cfg.minimo_baseline)
            if base is None:
                base = baseline_de([l.valor(campo) for l in historico_c], campo,
                                   "todos", cfg.minimo_baseline)
            if base is not None:
                z = base.z(atual)
                # Pressão de óleo: anomalia é para BAIXO.
                z_efetivo = -z if campo == "pressao_oleo_bar" else z
                if z_efetivo >= 2.0:
                    pontos = min(26.0, (z_efetivo - 1.5) * 7)
                    evidencias.append(Evidencia(
                        f"{campo}_z", f"{campo} {atual:.2f} vs baseline {base.regime} "
                        f"{base.mediana:.2f} (z robusto {z_efetivo:.1f}, n={base.amostras})",
                        round(pontos, 1), round(atual, 2), round(base.mediana, 2)))
                # Deriva lenta: CUSUM + inclinação na série completa do regime.
                serie = [l.valor(campo) for l in confirmadas if l.regime == regime_atual]
                if len(serie) >= 12 and campo in ("vibracao_mm_s", "temperatura_c"):
                    cusum = cusum_alta(serie[-21:], base.mediana, 0.5, base.sigma)
                    if cusum >= 5:
                        evidencias.append(Evidencia(
                            f"{campo}_cusum", f"deriva sustentada de {campo} (CUSUM {cusum:.1f}, "
                            f"EWMA {ewma(serie):.2f}, inclinação {inclinacao(serie[-14:]):+.3f}/leitura)",
                            10.0, round(cusum, 1), 5.0))

        # Limiares absolutos (severidade), independentes do baseline.
        vib = metricas.get("vibracao_mm_s") or 0
        if vib >= cfg.vibracao_critica:
            evidencias.append(Evidencia("vibracao_severa",
                                        f"vibração {vib:.1f} mm/s RMS ≥ {cfg.vibracao_critica:g} (severa)",
                                        30, vib, cfg.vibracao_critica))
        elif vib >= cfg.vibracao_alerta:
            evidencias.append(Evidencia("vibracao_alta",
                                        f"vibração {vib:.1f} mm/s RMS ≥ {cfg.vibracao_alerta:g}",
                                        16, vib, cfg.vibracao_alerta))
        temp = metricas.get("temperatura_c") or 0
        if temp >= cfg.temperatura_critica:
            evidencias.append(Evidencia("temperatura_alta",
                                        f"temperatura média {temp:.0f} °C ≥ {cfg.temperatura_critica:g} °C",
                                        22, temp, cfg.temperatura_critica))
        elif temp >= cfg.temperatura_alerta:
            evidencias.append(Evidencia("temperatura_alta",
                                        f"temperatura média {temp:.0f} °C ≥ {cfg.temperatura_alerta:g} °C",
                                        10, temp, cfg.temperatura_alerta))
        pressao = metricas.get("pressao_oleo_bar")
        # Média da janela dilui queda sustentada: 3+ leituras baixas contam.
        if pressao is not None and regime_atual in ("operacao", "carga_alta") \
                and (pressao < cfg.pressao_oleo_minima
                     or (metricas.get("pressao_baixa_leituras") or 0) >= 3):
            evidencias.append(Evidencia("pressao_oleo_baixa",
                                        f"pressão de óleo {pressao:.1f} bar em operação",
                                        26, pressao, cfg.pressao_oleo_minima))
        if any(e.regra == "consumo_l_h_z" and e.contribuicao >= 14 for e in evidencias):
            evidencias.append(Evidencia("consumo_alto", "consumo muito acima do baseline do regime", 4))

        # Óleo: usa a amostra laboratorial mais recente.
        com_oleo = [l for l in leituras if l.ferro_ppm is not None or l.tan is not None
                    or l.viscosidade_desvio_pct is not None or l.silicio_ppm is not None]
        if com_oleo:
            ultima = com_oleo[-1]
            metricas["ferro_ppm"] = ultima.ferro_ppm
            evidencias.extend(avaliar_oleo(ultima))
        else:
            metricas["ferro_ppm"] = None

        score = min(100.0, sum(e.contribuicao for e in evidencias))
        nivel = (Nivel.CRITICO if score >= cfg.limiar_critico else
                 Nivel.ALERTA if score >= cfg.limiar_alerta else
                 Nivel.OBSERVAR if score >= cfg.limiar_observar else Nivel.OK)
        causa, acao, _peca = diagnosticar(metricas, evidencias)
        return Alerta(
            ativo=leituras[-1].ativo, tipo=leituras[-1].tipo, nivel=nivel,
            score=round(score, 1), causa_provavel=causa, acao_recomendada=acao,
            regime=regime_atual, instante=leituras[-1].instante,
            evidencias=sorted(evidencias, key=lambda e: -e.contribuicao),
            qualidade=problemas_qualidade(leituras),
            metricas=metricas,
        )

    def analisar(self, leituras: list[Leitura]) -> list[Alerta]:
        por_ativo: dict[str, list[Leitura]] = defaultdict(list)
        for leitura in leituras:
            por_ativo[leitura.ativo].append(leitura)
        alertas = [self.analisar_ativo(v) for v in por_ativo.values()]
        return sorted(alertas, key=lambda a: (-a.nivel.ordem, -a.score, a.ativo))

    # ---------- alerta vira OS ----------
    def gerar_ordens(self, alertas: list[Alerta],
                     agora: datetime | None = None) -> list[OrdemServico]:
        agora = agora or datetime.now(timezone.utc)
        prazos = {Nivel.CRITICO: ("P1", 24), Nivel.ALERTA: ("P2", 24 * 7),
                  Nivel.OBSERVAR: ("P3", 24 * 30)}
        ordens: list[OrdemServico] = []
        for i, alerta in enumerate([a for a in alertas if a.nivel != Nivel.OK], start=1):
            prioridade, prazo = prazos[alerta.nivel]
            _causa, _acao, peca = diagnosticar(alerta.metricas, alerta.evidencias)
            evid = "; ".join(e.descricao for e in alerta.evidencias[:4]) or "sem evidência detalhada"
            ordens.append(OrdemServico(
                numero=f"OS-{agora:%Y%m%d}-{i:03d}", ativo=alerta.ativo, tipo=alerta.tipo,
                prioridade=prioridade,
                titulo=f"[{alerta.nivel.value}] {alerta.causa_provavel}",
                descricao=f"Score {alerta.score:.0f}/100. Evidências: {evid}. Ação: {alerta.acao_recomendada}",
                prazo_horas=prazo, peca_provavel=peca,
                responsavel="PCM / líder de manutenção",
                criada_em=agora, score_origem=alerta.score,
            ))
        return ordens
