"""CLI do Vigia da Frota.

Exemplos:
  python -m preditiva demo
  python -m preditiva analisar telemetria.csv --saida saida/
  python -m preditiva servir --porta 8765
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import servir
from .ingestao import escrever_csv, ler_csv, ler_json_texto
from .modelos import Leitura
from .motor import MotorPreditivo
from .relatorio import alertas_csv, alertas_json, dashboard_html, ordens_json, salvar
from .sintetico import gerar

RAIZ = Path(__file__).resolve().parents[2]


def _exportar(leituras: list[Leitura], saida: Path) -> dict:
    motor = MotorPreditivo()
    alertas = motor.analisar(leituras)
    ordens = motor.gerar_ordens(alertas)
    saida.mkdir(parents=True, exist_ok=True)
    salvar(dashboard_html(alertas, ordens), saida / "dashboard.html")
    salvar(alertas_json(alertas), saida / "alertas.json")
    salvar(alertas_csv(alertas), saida / "alertas.csv")
    salvar(ordens_json(ordens), saida / "ordens_servico.json")
    return {"ativos": len(alertas), "ordens": len(ordens),
            "criticos": sum(1 for a in alertas if a.nivel.value == "CRITICO"),
            "saida": str(saida),
            "top5": [{"ativo": a.ativo, "nivel": a.nivel.value, "score": a.score,
                      "causa": a.causa_provavel} for a in alertas[:5]]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vigia-da-frota",
                                     description="Vigia da Frota — manutenção preditiva")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_demo = sub.add_parser("demo", help="gera dados sintéticos e analisa")
    p_demo.add_argument("--ativos", type=int, default=30)
    p_demo.add_argument("--dias", type=int, default=90)
    p_demo.add_argument("--saida", default=str(RAIZ))

    p_an = sub.add_parser("analisar", help="analisa CSV/JSON de telemetria")
    p_an.add_argument("arquivo")
    p_an.add_argument("--saida", default=str(RAIZ / "saida"))

    p_sv = sub.add_parser("servir", help="sobe API local")
    p_sv.add_argument("--host", default="127.0.0.1")
    p_sv.add_argument("--porta", type=int, default=8765)
    p_sv.add_argument("--arquivo", default=None, help="CSV inicial (senão usa demo)")

    args = parser.parse_args(argv)

    if args.comando == "demo":
        leituras = gerar(args.ativos, args.dias)
        saida = Path(args.saida)
        escrever_csv(leituras, saida / "data" / "telemetria_sintetica.csv")
        print(json.dumps(_exportar(leituras, saida), ensure_ascii=False, indent=2))
        return 0

    if args.comando == "analisar":
        caminho = Path(args.arquivo)
        if not caminho.exists():
            print(f"arquivo não encontrado: {caminho}", file=sys.stderr)
            return 2
        if caminho.suffix.lower() == ".json":
            leituras, erros = ler_json_texto(caminho.read_text(encoding="utf-8-sig"))
        else:
            leituras, erros = ler_csv(caminho)
        for erro in erros:
            print(f"aviso ingestão: {erro}", file=sys.stderr)
        if not leituras:
            print("nenhuma leitura válida", file=sys.stderr)
            return 2
        print(json.dumps(_exportar(leituras, Path(args.saida)), ensure_ascii=False, indent=2))
        return 0

    if args.comando == "servir":
        if args.arquivo:
            leituras, erros = ler_csv(args.arquivo)
            for erro in erros:
                print(f"aviso ingestão: {erro}", file=sys.stderr)
        else:
            leituras = gerar()
        servir(leituras, args.host, args.porta)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
