"""Interface de terminal: cores, menus, tabelas e mensagens."""

from __future__ import annotations

import os
import re
import shutil
import sys
from typing import List, Optional, Sequence

_RESET = "\033[0m"
_STYLES = {
    "bold": "1",
    "dim": "2",
    "underline": "4",
    "red": "31",
    "green": "32",
    "yellow": "33",
    "blue": "34",
    "magenta": "35",
    "cyan": "36",
    "gray": "90",
}
_ANSI_RE = re.compile(r"\033\[[0-9;]*m")

COLOR = False


def _enable_ansi() -> bool:
    """Liga as cores ANSI no console do Windows (10+)."""

    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def setup_console() -> None:
    global COLOR
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    COLOR = bool(
        _enable_ansi()
        and not os.environ.get("NO_COLOR")
        and sys.stdout.isatty()
    )


def width() -> int:
    return max(64, min(shutil.get_terminal_size((88, 24)).columns, 100))


def paint(text: str, *styles: str) -> str:
    if not COLOR or not styles:
        return text
    codes = [_STYLES[style] for style in styles if style in _STYLES]
    if not codes:
        return text
    return f"\033[{';'.join(codes)}m{text}{_RESET}"


# --------------------------------------------------------------------------- #
# mensagens
# --------------------------------------------------------------------------- #
def out(text: str = "") -> None:
    print(text)


def info(message: str) -> None:
    print(paint("•", "cyan") + " " + message)


def ok(message: str) -> None:
    print(paint("✔", "green") + " " + message)


def warn(message: str) -> None:
    print(paint("!", "yellow") + " " + message)


def err(message: str) -> None:
    print(paint("✖", "red") + " " + message)


def note(message: str) -> None:
    print(paint("  " + message, "gray"))


def output(line: str) -> None:
    print(paint("    │ " + line, "gray"))


def command(text: str) -> None:
    print(paint("    $ " + text, "blue"))


def step(index: int, total: int, title: str) -> None:
    out()
    print(paint(f"  [{index}/{total}] ", "magenta") + paint(title, "bold"))


def section(title: str) -> None:
    out()
    line = "── " + title + " " + "─" * max(0, width() - len(title) - 4)
    print(paint(line, "cyan"))


def banner() -> None:
    inner = 60
    content = inner - 2

    def border(left: str, right: str) -> None:
        print(paint("  " + left + "─" * inner + right, "cyan"))

    def row(text: str, *styles: str) -> None:
        print(paint("  │ ", "cyan") + paint(text.ljust(content), *styles) + paint(" │", "cyan"))

    out()
    border("┌", "┐")
    title, subtitle = "FORMATADOR DE PENDRIVES", "  ·  100% Python"
    gap = " " * max(0, content - len(title) - len(subtitle))
    print(
        paint("  │ ", "cyan")
        + paint(title, "bold", "white")
        + paint(subtitle, "gray")
        + gap
        + paint(" │", "cyan")
    )
    row("formatação segura de dispositivos removíveis")
    border("└", "┘")


def demo_banner() -> None:
    out()
    print(
        paint(
            "  MODO DEMONSTRAÇÃO: nada real será apagado. "
            "Os comandos aparecem na tela, mas não são executados.",
            "bold",
            "yellow",
        )
    )


# --------------------------------------------------------------------------- #
# tamanhos
# --------------------------------------------------------------------------- #
def human_size(num_bytes: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes or 0)
    index = 0
    while value >= 1000 and index < len(units) - 1:
        value /= 1000.0
        index += 1
    if index == 0:
        return f"{int(value)} B"
    return f"{value:.1f}".replace(".", ",") + " " + units[index]


# --------------------------------------------------------------------------- #
# entrada de dados
# --------------------------------------------------------------------------- #
def ask_raw(prompt: str, default: Optional[str] = None) -> str:
    suffix = f" [{default}]" if default not in (None, "") else ""
    try:
        raw = input(paint(f"{prompt}{suffix}: ", "bold", "cyan"))
    except EOFError as exc:  # entrada fechada (pipe/CI)
        raise KeyboardInterrupt from exc
    return raw.strip()


def ask(prompt: str, default: Optional[str] = None) -> str:
    while True:
        raw = ask_raw(prompt, default)
        if raw:
            return raw
        if default:
            return default
        warn("Digite alguma coisa.")


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    hint = "S/n" if default else "s/N"
    while True:
        raw = ask_raw(f"{prompt} [{hint}]").lower()
        if not raw:
            return default
        if raw in ("s", "sim", "y", "yes"):
            return True
        if raw in ("n", "nao", "não", "no"):
            return False
        warn("Responda com s (sim) ou n (não).")


def menu(
    question: str,
    options: Sequence[str],
    default: int = 0,
    footer: Optional[Sequence[str]] = None,
) -> int:
    out()
    out(paint(question, "bold"))
    for index, option in enumerate(options, 1):
        marker = paint("   ← padrão", "gray") if index - 1 == default else ""
        out(f"  {index}) {option}{marker}")
    if footer:
        out()
        for line in footer:
            out(paint("  " + line, "gray"))
    out()
    while True:
        raw = ask_raw(f"Escolha de 1 a {len(options)}", str(default + 1))
        if not raw:
            raw = str(default + 1)
        try:
            value = int(raw)
        except ValueError:
            warn("Digite o número da opção.")
            continue
        if 1 <= value <= len(options):
            return value - 1
        warn(f"Escolha um número entre 1 e {len(options)}.")


# --------------------------------------------------------------------------- #
# tabela
# --------------------------------------------------------------------------- #
def _visible_len(text: str) -> int:
    return len(_ANSI_RE.sub("", text))


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    aligns: Optional[Sequence[str]] = None,
) -> None:
    columns = len(headers)
    widths = [max(2, _visible_len(header)) for header in headers]
    for row in rows:
        for index, cell in enumerate(row[:columns]):
            widths[index] = max(widths[index], _visible_len(str(cell)))
    align = list(aligns or ["left"] * columns)

    def render(cells: Sequence[str]) -> str:
        parts: List[str] = []
        for index, cell in enumerate(cells):
            cell = str(cell)
            padding = " " * (widths[index] - _visible_len(cell))
            if align[index] == "right":
                parts.append(padding + cell)
            elif align[index] == "center":
                left = len(padding) // 2
                parts.append(" " * left + cell + " " * (len(padding) - left))
            else:
                parts.append(cell + padding)
        return "  " + "  ".join(parts).rstrip()

    out(paint(render(headers), "bold"))
    out("  " + "  ".join("─" * w for w in widths))
    for row in rows:
        out(render(row))
