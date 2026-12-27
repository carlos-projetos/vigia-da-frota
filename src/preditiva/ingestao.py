"""Ingestão e validação de telemetria (CSV/JSON/lista de dicts).

Aceita nomes de coluna em pt-BR e EN via aliases. Erro de linha é coletado
com número da linha; linha inválida não derruba o lote inteiro.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Iterable

from .modelos import Leitura

ALIASES: dict[str, tuple[str, ...]] = {
    "ativo": ("ativo", "asset", "asset_id", "equipamento", "maquina", "máquina", "frota"),
    "tipo": ("tipo", "type", "categoria"),
    "instante": ("instante", "timestamp", "data", "datetime", "hora", "ts"),
    "dia": ("dia", "day"),
    "horas": ("horas", "horimetro", "horímetro", "hours", "engine_hours"),
    "vibracao_mm_s": ("vibracao_mm_s", "vibracao", "vibração", "vibration", "vibration_mm_s"),
    "temperatura_c": ("temperatura_c", "temperatura", "temperature", "temp"),
    "rpm": ("rpm", "rotacao", "rotação"),
    "carga_pct": ("carga_pct", "carga", "load_pct", "load"),
    "velocidade_kmh": ("velocidade_kmh", "velocidade", "speed_kmh", "speed"),
    "consumo_l_h": ("consumo_l_h", "consumo", "fuel_l_h", "consumption"),
    "pressao_oleo_bar": ("pressao_oleo_bar", "pressao_oleo", "oil_pressure_bar"),
    "ferro_ppm": ("ferro_ppm", "ferro", "fe_ppm", "iron_ppm"),
    "cobre_ppm": ("cobre_ppm", "cobre", "cu_ppm"),
    "silicio_ppm": ("silicio_ppm", "silicio", "silício", "si_ppm"),
    "viscosidade_desvio_pct": ("viscosidade_desvio_pct", "viscosidade_desvio", "viscosity_dev_pct"),
    "tan": ("tan",),
    "tbn": ("tbn",),
    "iso4406": ("iso4406", "iso_4406", "contagem_particulas"),
    "horas_no_oleo": ("horas_no_oleo", "horas_oleo", "oil_hours"),
    "regime": ("regime",),
    "fonte": ("fonte", "source"),
}

_NUMERICOS = (
    "horas", "vibracao_mm_s", "temperatura_c", "rpm", "carga_pct",
    "velocidade_kmh", "consumo_l_h", "pressao_oleo_bar", "ferro_ppm",
    "cobre_ppm", "silicio_ppm", "viscosidade_desvio_pct", "tan", "tbn",
    "horas_no_oleo",
)

# Faixas físicas plausíveis: fora disso é problema de sensor, não de máquina.
FAIXAS: dict[str, tuple[float, float]] = {
    "vibracao_mm_s": (0.0, 200.0),
    "temperatura_c": (-40.0, 250.0),
    "rpm": (0.0, 12000.0),
    "carga_pct": (0.0, 150.0),
    "velocidade_kmh": (0.0, 200.0),
    "consumo_l_h": (0.0, 500.0),
    "pressao_oleo_bar": (0.0, 30.0),
    "ferro_ppm": (0.0, 5000.0),
}


class ErroIngestao(ValueError):
    pass


def _normalizar_chaves(row: dict[str, Any]) -> dict[str, Any]:
    baixo = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    out: dict[str, Any] = {}
    for campo, nomes in ALIASES.items():
        for nome in nomes:
            if nome in baixo and baixo[nome] not in (None, ""):
                out[campo] = baixo[nome]
                break
    return out


def _numero(valor: Any, campo: str) -> float | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, str):
        valor = valor.strip().replace(",", ".")
    try:
        return float(valor)
    except (TypeError, ValueError) as exc:
        raise ErroIngestao(f"campo {campo} não numérico: {valor!r}") from exc


def _instante(norm: dict[str, Any], base: datetime) -> datetime:
    bruto = norm.get("instante")
    if bruto not in (None, ""):
        if isinstance(bruto, datetime):
            dt = bruto
        else:
            texto = str(bruto).strip().replace("Z", "+00:00")
            try:
                dt = datetime.fromisoformat(texto)
            except ValueError:
                for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
                    try:
                        dt = datetime.strptime(texto, fmt)
                        break
                    except ValueError:
                        continue
                else:
                    raise ErroIngestao(f"instante inválido: {bruto!r}")
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    dia = norm.get("dia")
    if dia not in (None, ""):
        return base + timedelta(days=float(dia))
    raise ErroIngestao("sem instante nem dia")


def converter_linha(row: dict[str, Any], base: datetime | None = None) -> Leitura:
    base = base or datetime(2026, 1, 1, tzinfo=timezone.utc)
    norm = _normalizar_chaves(row)
    ativo = str(norm.get("ativo") or "").strip()
    if not ativo:
        raise ErroIngestao("ativo ausente")
    kwargs: dict[str, Any] = {
        "ativo": ativo,
        "tipo": str(norm.get("tipo") or "ativo").strip().lower(),
        "instante": _instante(norm, base),
        "iso4406": str(norm["iso4406"]).strip() if norm.get("iso4406") else None,
        "regime": str(norm["regime"]).strip().lower() if norm.get("regime") else None,
        "fonte": str(norm.get("fonte") or "csv"),
    }
    for campo in _NUMERICOS:
        kwargs[campo] = _numero(norm.get(campo), campo)
    return Leitura(**kwargs)


def converter_linhas(
    rows: Iterable[dict[str, Any]], base: datetime | None = None
) -> tuple[list[Leitura], list[str]]:
    leituras: list[Leitura] = []
    erros: list[str] = []
    for i, row in enumerate(rows, start=2):  # linha 1 = cabeçalho
        try:
            leituras.append(converter_linha(row, base=base))
        except ErroIngestao as exc:
            erros.append(f"linha {i}: {exc}")
    leituras.sort(key=lambda l: (l.ativo, l.instante))
    return leituras, erros


def ler_csv_texto(texto: str) -> tuple[list[Leitura], list[str]]:
    amostra = texto[:2048]
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters=",;\t")
    except csv.Error:
        dialeto = csv.excel
    leitor = csv.DictReader(io.StringIO(texto), dialect=dialeto)
    if not leitor.fieldnames:
        raise ErroIngestao("CSV sem cabeçalho")
    return converter_linhas(leitor)


def ler_csv(caminho: str | Path) -> tuple[list[Leitura], list[str]]:
    return ler_csv_texto(Path(caminho).read_text(encoding="utf-8-sig"))


def ler_json_texto(texto: str) -> tuple[list[Leitura], list[str]]:
    dados = json.loads(texto)
    if isinstance(dados, dict):
        dados = dados.get("leituras") or dados.get("rows") or []
    if not isinstance(dados, list):
        raise ErroIngestao("JSON deve ser lista de leituras")
    return converter_linhas(dados)


def escrever_csv(leituras: Iterable[Leitura], caminho: str | Path) -> Path:
    leituras = list(leituras)
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    campos = list(leituras[0].para_dict()) if leituras else ["ativo", "instante"]
    with caminho.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        for leitura in leituras:
            w.writerow(leitura.para_dict())
    return caminho
