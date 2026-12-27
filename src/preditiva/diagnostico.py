"""Diagnóstico por regras físicas explicáveis.

Anomalia ≠ diagnóstico. Sem espectro de vibração, o sistema aponta família
provável e inspeção necessária — nunca afirma peça condenada.
"""
from __future__ import annotations

from .modelos import Evidencia


def diagnosticar(metricas: dict, evidencias: list[Evidencia]) -> tuple[str, str, str]:
    """Retorna (causa_provavel, acao, peca_provavel)."""
    regras = {e.regra for e in evidencias}
    vib = metricas.get("vibracao_mm_s") or 0
    temp = metricas.get("temperatura_c") or 0
    ferro = metricas.get("ferro_ppm") or 0

    if ("oleo_silicio" in regras) and (ferro >= 40 or vib >= 4.5):
        return ("contaminação externa (poeira) com desgaste em curso",
                "Inspecionar filtro de ar, vedação e respiro; trocar óleo/filtro e reamostrar",
                "filtro de ar / kit de vedação")
    if vib >= 4.5 and (ferro >= 40 or "oleo_ferro_taxa" in regras or "oleo_ferro" in regras):
        return ("rolamento/lubrificação provável (vibração + metal no óleo)",
                "Inspecionar rolamento e lubrificação em até 7 dias; coletar espectro/envelope",
                "rolamento / lubrificante")
    if vib >= 7.1:
        return ("vibração severa — desbalanceamento, desalinhamento, folga ou rolamento",
                "Reduzir carga e inspecionar de imediato; espectro para separar 1×/2×/harmônicos",
                "a definir após espectro")
    if temp >= 105 or "temperatura_alta" in regras:
        return ("superaquecimento — arrefecimento, carga ou lubrificação",
                "Verificar radiador, nível, correia/ventoinha, termostática e carga de trabalho",
                "item de arrefecimento")
    if "pressao_oleo_baixa" in regras:
        return ("pressão de óleo baixa — bomba, folga, nível ou sensor",
                "Confirmar com manômetro mecânico antes de operar sob carga",
                "bomba de óleo / sensor")
    if "oleo_tan_tbn" in regras or "oleo_viscosidade" in regras:
        return ("óleo degradado (oxidação/viscosidade)",
                "Trocar óleo e filtro; investigar causa (temperatura, combustível, intervalo)",
                "óleo + filtro")
    if "consumo_alto" in regras:
        return ("consumo acima do baseline do regime — injeção, filtro, carga ou vazamento",
                "Conferir filtros, vazamentos e registrar operação por talhão/rota",
                "filtros")
    if evidencias:
        return ("anomalia em elevação sem assinatura fechada",
                "Aumentar frequência de leitura e inspecionar na próxima janela",
                "—")
    return ("sem anomalia relevante", "Monitorar na rotina", "—")
