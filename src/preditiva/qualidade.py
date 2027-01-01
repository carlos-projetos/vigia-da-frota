"""Regime de operação e qualidade do dado/sensor.

Monitorar o monitoramento: sensor solto, morto ou fora de faixa gera aviso
de qualidade, não alerta de máquina. Regime separa partida/marcha lenta de
operação para não gerar falso alarme a cada troca de condição.
"""
from __future__ import annotations

import statistics
from dataclasses import replace

from .ingestao import FAIXAS
from .modelos import Leitura

REGIMES = ("parado", "marcha_lenta", "operacao", "carga_alta", "desconhecido")


def classificar_regime(leitura: Leitura) -> str:
    if leitura.regime:
        return leitura.regime
    rpm, carga, vel = leitura.rpm, leitura.carga_pct, leitura.velocidade_kmh
    if rpm is not None:
        if rpm < 50:
            return "parado"
        if rpm < 900 and (carga is None or carga < 25):
            return "marcha_lenta"
    if carga is not None and carga >= 80:
        return "carga_alta"
    if rpm is not None or carga is not None or (vel is not None and vel > 0):
        return "operacao"
    return "desconhecido"


def aplicar_regime(leituras: list[Leitura]) -> list[Leitura]:
    return [replace(l, regime=classificar_regime(l)) for l in leituras]


# Salto isolado: UMA leitura destoa e as vizinhas estavam normais — na
# última posição (aguardando confirmação) ou no meio da janela (a leitura
# seguinte já desconfirmou). Isso é sensor/conector até prova em contrário
# e NÃO pontua como máquina. Salto sustentado (2+ leituras altas seguidas)
# não é isolado e pontua normalmente.
_SALTO = {  # campo: (razão mínima vs mediana, diferença mínima)
    "vibracao_mm_s": (3.0, 4.0),
    "temperatura_c": (1.25, 20.0),
    "consumo_l_h": (2.5, 10.0),
}


def _eh_salto(valor: float, mediana: float, campo: str) -> bool:
    if campo == "pressao_oleo_bar":  # anomalia é para baixo
        return mediana >= 1.0 and valor < mediana * 0.4
    razao, diferenca = _SALTO.get(campo, (3.0, 4.0))
    return mediana > 0 and valor > mediana * razao and valor - mediana > diferenca


def indices_pico_isolado(valores: list[float], campo: str) -> set[int]:
    """Índices de leituras isoladas sem confirmação das vizinhas."""
    if len(valores) < 4:
        return set()
    mediana = statistics.median(valores)
    isolados = set()
    for i, valor in enumerate(valores):
        if not _eh_salto(valor, mediana, campo):
            continue
        vizinhos = [valores[j] for j in (i - 1, i + 1) if 0 <= j < len(valores)]
        # Vizinho também em salto = sustentado, pontua como máquina.
        if vizinhos and not any(_eh_salto(v, mediana, campo) for v in vizinhos):
            isolados.add(i)
    return isolados


def pico_isolado(valores: list[float], campo: str) -> bool:
    """True se a última leitura é salto brusco sem confirmação."""
    return bool(valores) and (len(valores) - 1) in indices_pico_isolado(valores, campo)


def problemas_qualidade(leituras: list[Leitura]) -> list[str]:
    """Problemas de sensor/dado nas leituras recentes de um ativo."""
    problemas: list[str] = []
    if not leituras:
        return ["sem leituras"]
    for campo, (minimo, maximo) in FAIXAS.items():
        valores = [l.valor(campo) for l in leituras]
        presentes = [v for v in valores if v is not None]
        if not presentes:
            continue
        fora = [v for v in presentes if v < minimo or v > maximo]
        if fora:
            problemas.append(f"{campo} fora da faixa física ({fora[-1]:g}) — verificar sensor")
        # Sensor travado: mesmo valor repetido em janela longa.
        if len(presentes) >= 8 and len(set(presentes[-8:])) == 1 and campo in (
            "vibracao_mm_s", "temperatura_c",
        ):
            problemas.append(f"{campo} travado em {presentes[-1]:g} há 8+ leituras — sensor suspeito")
        # Salto brusco isolado costuma ser sensor/conector, não degradação.
        isolados = indices_pico_isolado(presentes, campo)
        recentes_isolados = [i for i in isolados if i >= len(presentes) - 7]
        if recentes_isolados:
            i = max(recentes_isolados)
            mediana = statistics.median(presentes)
            estado = ("aguardando confirmação" if i == len(presentes) - 1
                      else "desconfirmado pela leitura seguinte")
            problemas.append(f"{campo} salto brusco isolado ({mediana:g} → {presentes[i]:g}) "
                             f"— {estado}, não pontuado como máquina")
    # Horímetro andando para trás = troca de painel/erro de digitação.
    horas = [l.horas for l in leituras if l.horas is not None]
    if any(b < a for a, b in zip(horas, horas[1:])):
        problemas.append("horímetro retrocedeu — verificar painel/registro")
    return problemas
