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


# Salto isolado: só a ÚLTIMA leitura destoa e as anteriores estavam normais.
# Isso é sensor/conector até prova em contrário — exige confirmação em
# leitura seguinte antes de pontuar como máquina. Salto sustentado
# (2+ leituras altas) NÃO é isolado e pontua normalmente.
_SALTO = {  # campo: (razão mínima vs mediana, diferença mínima)
    "vibracao_mm_s": (4.0, 5.0),
    "temperatura_c": (1.25, 20.0),
    "consumo_l_h": (2.5, 10.0),
}


def pico_isolado(valores: list[float], campo: str) -> bool:
    """True se só o último valor é um salto brusco sem confirmação."""
    if len(valores) < 4:
        return False
    ultimo, anteriores = valores[-1], valores[:-1]
    mediana = statistics.median(anteriores)
    if campo == "pressao_oleo_bar":  # anomalia é para baixo
        return mediana >= 1.0 and ultimo < mediana * 0.4 and anteriores[-1] >= mediana * 0.7
    razao, diferenca = _SALTO.get(campo, (4.0, 5.0))
    if mediana <= 0:
        return False
    # A penúltima também alta = salto sustentado, não isolado.
    if anteriores[-1] > mediana * razao:
        return False
    return ultimo > mediana * razao and ultimo - mediana > diferenca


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
        if pico_isolado(presentes, campo):
            mediana = statistics.median(presentes[:-1])
            problemas.append(f"{campo} salto brusco isolado ({mediana:g} → {presentes[-1]:g}) "
                             "— aguardando confirmação, não pontuado como máquina")
    # Horímetro andando para trás = troca de painel/erro de digitação.
    horas = [l.horas for l in leituras if l.horas is not None]
    if any(b < a for a, b in zip(horas, horas[1:])):
        problemas.append("horímetro retrocedeu — verificar painel/registro")
    return problemas
