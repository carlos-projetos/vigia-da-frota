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
        if len(presentes) >= 3:
            anteriores = presentes[:-1]
            mediana = statistics.median(anteriores)
            ultimo = presentes[-1]
            if mediana > 0 and ultimo > mediana * 4 and ultimo - mediana > 5:
                problemas.append(f"{campo} salto brusco isolado ({mediana:g} → {ultimo:g}) — confirmar leitura")
    # Horímetro andando para trás = troca de painel/erro de digitação.
    horas = [l.horas for l in leituras if l.horas is not None]
    if any(b < a for a, b in zip(horas, horas[1:])):
        problemas.append("horímetro retrocedeu — verificar painel/registro")
    return problemas
