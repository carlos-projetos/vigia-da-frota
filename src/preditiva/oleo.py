"""Regras de análise de óleo lubrificante.

Limites aqui são pontos de partida genéricos de literatura de manutenção,
NÃO substituem limite do fabricante do motor/componente nem do laboratório.
Metal é avaliado como taxa (ppm por 1.000 h no óleo), não só valor absoluto:
40 ppm em 100 h é muito pior que 40 ppm em 500 h.
"""
from __future__ import annotations

from .modelos import Evidencia, Leitura


def taxa_ppm_1000h(ppm: float | None, horas_no_oleo: float | None) -> float | None:
    if ppm is None or not horas_no_oleo or horas_no_oleo <= 0:
        return None
    return ppm / horas_no_oleo * 1000.0


def _iso4406_ultimo(codigo: str | None) -> int | None:
    if not codigo:
        return None
    try:
        return int(str(codigo).replace("/", " ").split()[-1])
    except (ValueError, IndexError):
        return None


def avaliar_oleo(leitura: Leitura) -> list[Evidencia]:
    ev: list[Evidencia] = []
    taxa_fe = taxa_ppm_1000h(leitura.ferro_ppm, leitura.horas_no_oleo)
    if taxa_fe is not None:
        if taxa_fe >= 150:
            ev.append(Evidencia("oleo_ferro_taxa", f"ferro {leitura.ferro_ppm:g} ppm em "
                                f"{leitura.horas_no_oleo:g} h no óleo = {taxa_fe:.0f} ppm/1.000h (desgaste acelerado)",
                                22, taxa_fe, 150))
        elif taxa_fe >= 70:
            ev.append(Evidencia("oleo_ferro_taxa", f"taxa de ferro {taxa_fe:.0f} ppm/1.000h elevada",
                                12, taxa_fe, 70))
    elif leitura.ferro_ppm is not None and leitura.ferro_ppm >= 80:
        ev.append(Evidencia("oleo_ferro", f"ferro {leitura.ferro_ppm:g} ppm (sem horas no óleo p/ taxa)",
                            12, leitura.ferro_ppm, 80))

    if leitura.silicio_ppm is not None and leitura.silicio_ppm >= 25:
        ev.append(Evidencia("oleo_silicio", f"silício {leitura.silicio_ppm:g} ppm — poeira/contaminação "
                            "externa provável (filtro de ar/vedação)", 12, leitura.silicio_ppm, 25))
    if leitura.cobre_ppm is not None and leitura.cobre_ppm >= 40:
        ev.append(Evidencia("oleo_cobre", f"cobre {leitura.cobre_ppm:g} ppm — desgaste de bucha/bronzina",
                            10, leitura.cobre_ppm, 40))
    if leitura.viscosidade_desvio_pct is not None:
        desvio = leitura.viscosidade_desvio_pct
        if abs(desvio) >= 20:
            ev.append(Evidencia("oleo_viscosidade", f"viscosidade {desvio:+.0f}% vs óleo novo — troca indicada",
                                14, desvio, 20))
        elif abs(desvio) >= 10:
            ev.append(Evidencia("oleo_viscosidade", f"viscosidade {desvio:+.0f}% vs óleo novo — investigar",
                                7, desvio, 10))
    if leitura.tan is not None and leitura.tbn is not None and leitura.tan >= leitura.tbn:
        ev.append(Evidencia("oleo_tan_tbn", f"TAN {leitura.tan:g} ≥ TBN {leitura.tbn:g} — óleo oxidado/sem reserva alcalina",
                            14, leitura.tan, leitura.tbn))
    iso = _iso4406_ultimo(leitura.iso4406)
    if iso is not None and iso >= 16:
        ev.append(Evidencia("oleo_particulas", f"ISO 4406 {leitura.iso4406} — contaminação por partículas alta",
                            10, float(iso), 16))
    return ev
