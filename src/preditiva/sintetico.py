"""Gerador de dados SINTÉTICOS para demonstração/teste. Não é dado real."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from .modelos import Leitura

TIPOS = ("trator", "colhedora", "carreta", "caminhao", "bomba", "motor")


def gerar(n_ativos: int = 30, dias: int = 90, seed: int = 42) -> list[Leitura]:
    """Cenários mistos: saudável, degradação lenta, falha rápida, poeira."""
    rng = random.Random(seed)
    inicio = datetime(2026, 9, 1, tzinfo=timezone.utc)
    leituras: list[Leitura] = []
    for i in range(n_ativos):
        tipo = TIPOS[i % len(TIPOS)]
        # 60% saudável: demo sem fadiga de alarme irreal.
        cenario = ("saudavel",) * 6 + ("degradacao", "degradacao", "poeira", "rapida")
        cenario = cenario[i % 10]
        base_vib = rng.uniform(1.8, 3.2)
        for d in range(dias):
            if cenario == "degradacao":
                vib = base_vib + 0.055 * d
                ferro = max(2.0, (vib - 3) * 14)
            elif cenario == "poeira":
                vib = base_vib + 0.03 * d
                ferro = 10 + 0.9 * d
            elif cenario == "rapida" and d >= dias - 6:
                vib = base_vib + 4.5
                ferro = 30.0
            else:
                vib = base_vib
                ferro = rng.uniform(3, 12)
            vib += rng.gauss(0, 0.25)
            temp = 78 + vib * 2.2 + rng.gauss(0, 2)
            leituras.append(Leitura(
                ativo=f"{tipo[:3].upper()}-{i + 1:02d}", tipo=tipo,
                instante=inicio + timedelta(days=d),
                horas=1000 + i * 137 + d * 8,
                vibracao_mm_s=round(max(0.2, vib), 2),
                temperatura_c=round(temp, 1),
                rpm=round(rng.uniform(1500, 2100)),
                carga_pct=round(rng.uniform(45, 85), 1),
                consumo_l_h=round(14 + vib + rng.gauss(0, 0.8), 1),
                pressao_oleo_bar=round(rng.uniform(2.8, 4.2), 2),
                ferro_ppm=round(max(0.0, ferro + rng.gauss(0, 2)), 1),
                silicio_ppm=round(38 if cenario == "poeira" and d == dias - 1 else rng.uniform(4, 12), 1),
                horas_no_oleo=250,
                fonte="sintetico",
            ))
    return leituras
