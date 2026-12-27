#!/usr/bin/env python3
"""Vigia da Frota — ponto de entrada simples.

  python3 sistema.py                  # demo sintética + dashboard
  python3 sistema.py analisar arq.csv # telemetria real
  python3 sistema.py servir           # API local :8765
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from preditiva.cli import main  # noqa: E402

if __name__ == "__main__":
    argv = sys.argv[1:] or ["demo"]
    raise SystemExit(main(argv))
