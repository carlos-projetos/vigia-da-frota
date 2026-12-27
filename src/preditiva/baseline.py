"""Baseline robusto por ativo+regime e detecção de tendência.

Mediana/MAD resiste a outlier; EWMA/CUSUM enxergam deriva lenta que o
limite fixo perde. Sem amostras suficientes, não há baseline: o motor
declara isso em vez de chutar.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass(frozen=True)
class Baseline:
    campo: str
    regime: str
    mediana: float
    mad: float
    amostras: int

    @property
    def sigma(self) -> float:
        # 1.4826*MAD ≈ desvio-padrão se a distribuição fosse normal.
        return max(1.4826 * self.mad, 1e-6)

    def z(self, valor: float) -> float:
        return (valor - self.mediana) / self.sigma


def baseline_de(valores: Iterable[Optional[float]], campo: str, regime: str,
                minimo: int = 8) -> Baseline | None:
    presentes = [float(v) for v in valores if v is not None]
    if len(presentes) < minimo:
        return None
    mediana = statistics.median(presentes)
    mad = statistics.median(abs(v - mediana) for v in presentes)
    # MAD zero (sensor quantizado): usa fração da mediana como piso.
    if mad == 0:
        mad = max(abs(mediana) * 0.02, 0.05)
    return Baseline(campo=campo, regime=regime, mediana=mediana, mad=mad,
                    amostras=len(presentes))


def ewma(valores: list[float], alfa: float = 0.3) -> float | None:
    if not valores:
        return None
    atual = valores[0]
    for v in valores[1:]:
        atual = alfa * v + (1 - alfa) * atual
    return atual


def cusum_alta(valores: list[float], referencia: float, folga_sigma: float,
               sigma: float) -> float:
    """CUSUM unilateral de alta: acumula excesso acima da referência."""
    soma = 0.0
    for v in valores:
        soma = max(0.0, soma + (v - referencia) / sigma - folga_sigma)
    return soma


def inclinacao(valores: list[float]) -> float:
    """Inclinação por leitura (regressão linear simples). 0 se <2 pontos."""
    n = len(valores)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2
    my = statistics.fmean(valores)
    den = sum((i - mx) ** 2 for i in range(n))
    if den == 0:
        return 0.0
    return sum((i - mx) * (v - my) for i, v in enumerate(valores)) / den
