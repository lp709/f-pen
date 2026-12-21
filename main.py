#!/usr/bin/env python3
"""Formatador de pendrives — ponto de entrada.

Uso:
    python main.py              # fluxo normal (pede tudo)
    python main.py --demo       # simulação completa, sem tocar em nada
    python main.py --list       # apenas lista os dispositivos
    python main.py --dry-run    # mostra o plano e os comandos, sem executar
"""

from __future__ import annotations

import argparse
import sys

from penformat import ui
from penformat.backends import BackendError
from penformat.runner import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="penformat",
        description="Formatador de pendrives para Linux, Windows e macOS.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "exemplos:\n"
            "  python main.py --demo --platform windows   simula tudo no estilo Windows\n"
            "  python main.py --list                      lista os discos\n"
            "  python main.py                             formata de verdade\n"
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="simula a formatação inteira sem alterar nenhum dispositivo",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="apenas lista os dispositivos encontrados e sai",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="monta e mostra o plano completo, mas não executa",
    )
    parser.add_argument(
        "--platform",
        choices=["linux", "windows", "macos"],
        help="pula a pergunta inicial e usa este sistema",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    ui.setup_console()
    try:
        return run(args)
    except KeyboardInterrupt:
        print()
        ui.warn("Cancelado pelo usuário. Nada foi alterado.")
        return 130
    except BackendError as exc:
        ui.err(str(exc))
        return 1
    except Exception as exc:  # último recurso: nunca deixar um traceback cru na tela
        ui.err(f"erro inesperado: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
