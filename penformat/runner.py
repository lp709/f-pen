"""Fluxo principal: perguntas, escolha do dispositivo, plano e execução."""

from __future__ import annotations

import os
import sys
from typing import List, Sequence

from . import ui
from .backends import Backend, DemoBackend, make_backend
from .fs_types import FILESYSTEMS, ORDER, recommendation, supported
from .labels import DEFAULT_LABEL, sanitize
from .models import Drive, FormatPlan

PLATFORM_LABELS = {"windows": "Windows", "linux": "Linux", "macos": "macOS"}
PLATFORM_ORDER = ["linux", "windows", "macos"]


def detect_platform() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


# --------------------------------------------------------------------------- #
# perguntas
# --------------------------------------------------------------------------- #
def ask_platform(default: str) -> str:
    ui.section("1. Sistema operacional")
    ui.info(f"Sistema detectado automaticamente: {PLATFORM_LABELS[default]}")
    options = [
        f"{PLATFORM_LABELS[key]}" + ("   (detectado)" if key == default else "")
        for key in PLATFORM_ORDER
    ]
    index = ui.menu(
        "Qual sistema você está usando?",
        options,
        default=PLATFORM_ORDER.index(default),
        footer=[
            "A resposta define quais comandos serão usados para formatar.",
            "Linux usa parted/mkfs, Windows usa PowerShell e macOS usa diskutil.",
        ],
    )
    return PLATFORM_ORDER[index]


def show_drives(drives: Sequence[Drive]) -> None:
    headers = ["#", "Dispositivo", "Modelo", "Tamanho", "Removível", "Conteúdo atual"]
    rows: List[List[str]] = []
    for index, drive in enumerate(drives, 1):
        content = ", ".join(
            f"{os.path.basename(part.device) or part.device} · "
            f"{part.filesystem or '?'} · {part.label or 'sem nome'}"
            for part in drive.partitions
        ) or "sem partições"
        if drive.is_system:
            content += "   [SISTEMA]"
        rows.append(
            [
                str(index),
                drive.display,
                drive.name,
                ui.human_size(drive.size_bytes),
                "sim" if drive.removable else "não",
                content,
            ]
        )
    ui.table(headers, rows, aligns=["right", "left", "left", "right", "center", "left"])


def choose_drive(drives: Sequence[Drive]) -> Drive:
    ui.section("2. Escolha o pendrive")
    show_drives(drives)
    options = [
        f"{drive.display}  —  {drive.name}  ({ui.human_size(drive.size_bytes)})"
        for drive in drives
    ]
    index = ui.menu("Qual dispositivo você quer formatar?", options)
    return drives[index]


def choose_filesystem(platform: str, size_bytes: int) -> str:
    ui.section("4. Tipo de formatação")

    recommended, reason = recommendation(platform, size_bytes)
    options: List[str] = []
    keys: List[str] = []

    for key in ORDER:
        if not supported(key, platform):
            continue
        fs = FILESYSTEMS[key]
        tag = "   ← RECOMENDADO" if key == recommended else ""
        options.append(f"{fs.name:<6} — {fs.hint}{tag}")
        keys.append(key)

    index = ui.menu(
        f"Qual tipo você quer? (recomendado: {FILESYSTEMS[recommended].name})",
        options,
        default=keys.index(recommended),
        footer=[f"Por que {FILESYSTEMS[recommended].name}? {reason}"],
    )
    choice = keys[index]
    ui.ok(f"{FILESYSTEMS[choice].name} selecionado.")
    ui.note(FILESYSTEMS[choice].summary)
    return choice


def ask_new_label(drive: Drive) -> str:
    """Pergunta se o usuário quer trocar o nome. Devolve '' para 'manter'."""

    ui.section("3. Nome do pendrive")
    current = drive.current_label
    ui.info(f"Nome atual: {current or '(o pendrive não tem nome)'}")

    if not ui.ask_yes_no("Quer mudar o nome do pendrive?", default=False):
        return ""

    return ui.ask("Digite o novo nome do pendrive")


def finalize_label(drive: Drive, fs_key: str, typed: str) -> str:
    """Encaixa o nome escolhido nas regras do sistema de arquivos."""

    fs = FILESYSTEMS[fs_key]

    if typed:
        label = sanitize(typed, fs)
        if label != typed.strip():
            ui.warn(
                f"O nome foi ajustado para {label!r} para respeitar as regras do {fs.name}."
            )
        else:
            ui.ok(f"Nome escolhido: {label}")
        return label

    current = drive.current_label
    if current:
        label = sanitize(current, fs)
        if label != current:
            ui.warn(f"O nome atual foi ajustado para {label!r} ({fs.name}).")
        else:
            ui.info(f"Mantendo o nome atual: {label}")
        return label

    label = sanitize(DEFAULT_LABEL, fs)
    ui.info(f"Como o pendrive não tinha nome, vou usar {label!r}.")
    return label


# --------------------------------------------------------------------------- #
# plano
# --------------------------------------------------------------------------- #
def show_plan(plan: FormatPlan) -> None:
    fs = FILESYSTEMS[plan.filesystem]
    ui.section("5. Plano de formatação")

    rows = [
        ("Dispositivo", f"{plan.drive.display}  —  {plan.drive.name}"),
        ("Tamanho", ui.human_size(plan.drive.size_bytes)),
        ("Sistema", PLATFORM_LABELS[plan.platform]),
        ("Formato", f"{fs.name}   ({fs.max_file_size})"),
        ("Rótulo", plan.label),
    ]
    for key, value in rows:
        ui.out(f"  {ui.paint(key.ljust(12), 'gray')}  {value}")

    ui.out()
    ui.out(ui.paint("  Passos que serão executados:", "bold"))
    for index, step in enumerate(plan.steps, 1):
        ui.out(f"   {index}) {step.title}")
        if step.argv:
            ui.command(step.preview())
        elif step.script:
            ui.out(ui.paint(f"      {step.shell}:", "gray"))
            for line in step.script.strip().splitlines():
                ui.out(ui.paint("        " + line, "gray"))

    if plan.notes:
        ui.out()
        for item in plan.notes:
            ui.note("• " + item)


def confirm(plan: FormatPlan) -> bool:
    ui.section("Confirmação")
    print(
        ui.paint(
            "  ATENÇÃO: TODOS os dados deste dispositivo serão apagados.",
            "bold",
            "red",
        )
    )
    print(
        ui.paint(
            "  Não existe desfazer. Confira se escolheu o pendrive certo.",
            "red",
        )
    )
    ui.out()
    typed = ui.ask_raw(
        f"Digite exatamente {plan.drive.display!r} para confirmar (ENTER cancela)"
    )
    return typed.lower() == plan.drive.display.lower()


# --------------------------------------------------------------------------- #
# fluxo completo
# --------------------------------------------------------------------------- #
def run(args) -> int:
    ui.banner()
    if args.demo:
        ui.demo_banner()

    platform = args.platform or ask_platform(detect_platform())

    if not args.demo and platform != detect_platform():
        ui.warn(
            f"você escolheu {PLATFORM_LABELS[platform]}, mas esta máquina é "
            f"{PLATFORM_LABELS[detect_platform()]}: os comandos provavelmente não vão funcionar."
        )

    real = make_backend(platform)
    backend: Backend = DemoBackend(real) if args.demo else real

    if args.list:
        ui.section("Dispositivos encontrados")
        drives = backend.list_drives()
        if not drives:
            ui.warn("Nenhum dispositivo encontrado.")
            return 1
        show_drives(drives)
        return 0

    issues = backend.preflight()
    if issues:
        ui.section("Verificação inicial")
        for issue in issues:
            ui.err(issue)
        ui.out()
        ui.info("Dica: rode com --demo para ver o programa inteiro sem tocar em nada.")
        return 2

    drives = backend.list_drives()
    if not drives:
        ui.err("Nenhum dispositivo encontrado. Conecte o pendrive e tente novamente.")
        return 1

    drive = choose_drive(drives)

    if drive.is_system:
        ui.out()
        ui.err(
            f"{drive.display} é o disco do sistema operacional. "
            "Por segurança o programa nunca formata esse dispositivo."
        )
        return 3

    if not drive.removable:
        ui.out()
        ui.warn(f"{drive.display} não foi identificado como dispositivo removível.")
        if not ui.ask_yes_no("Tem certeza que quer continuar?", default=False):
            ui.info("Cancelado. Nada foi alterado.")
            return 0

    ui.ok(f"Selecionado: {drive.display} — {drive.name}")

    typed_label = ask_new_label(drive)
    fs_key = choose_filesystem(platform, drive.size_bytes)
    label = finalize_label(drive, fs_key, typed_label)

    blockers = backend.problems(drive, fs_key)
    if blockers:
        ui.out()
        for blocker in blockers:
            ui.err(blocker)
        return 4

    plan = backend.build_plan(drive, fs_key, label)
    show_plan(plan)

    if args.dry_run:
        ui.out()
        ui.info("--dry-run: plano exibido, nada foi executado.")
        return 0

    if not confirm(plan):
        ui.out()
        ui.info("Cancelado. Nada foi alterado.")
        return 0

    ui.section("Executando")
    success = backend.execute(plan)
    if not success:
        return 5

    ui.section("6. Verificação")
    try:
        for current in backend.list_drives():
            if current.id == drive.id:
                ui.ok(f"{current.display} agora tem {len(current.partitions)} partição(ões):")
                for part in current.partitions:
                    ui.out(
                        f"   {part.device}   {part.filesystem or '?'}   "
                        f"{part.label or '(sem nome)'}"
                    )
                break
    except Exception as exc:  # verificação é opcional, não deve derrubar o programa
        ui.warn(f"não foi possível reler o dispositivo: {exc}")

    ui.out()
    ui.ok("Pronto! Você já pode remover o pendrive com segurança.")
    return 0
