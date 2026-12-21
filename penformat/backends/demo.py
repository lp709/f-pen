"""Backend de demonstração: mostra o programa inteiro sem tocar em nada real."""

from __future__ import annotations

import time
from typing import Dict, List, Tuple

from .. import ui
from ..models import Drive, FormatPlan, Partition, Step
from .base import Backend


def fake_drives(platform: str) -> List[Drive]:
    if platform == "windows":
        usb = Drive(
            id="3",
            display="Disco 3",
            name="SanDisk Cruzer Blade",
            size_bytes=16_000_000_000,
            removable=True,
            bus="USB",
            partitions=[
                Partition(
                    device="E:",
                    size_bytes=15_900_000_000,
                    filesystem="FAT32",
                    label="PENDRIVE",
                    mountpoint="E:\\",
                )
            ],
        )
        system = Drive(
            id="0",
            display="Disco 0",
            name="Samsung SSD 980 PRO 1TB",
            size_bytes=1_000_204_886_016,
            removable=False,
            bus="NVMe",
            is_system=True,
            partitions=[
                Partition(
                    device="C:",
                    size_bytes=999_000_000_000,
                    filesystem="NTFS",
                    label="Windows",
                    mountpoint="C:\\",
                )
            ],
        )
    elif platform == "macos":
        usb = Drive(
            id="/dev/disk4",
            display="/dev/disk4",
            name="SanDisk Cruzer Blade Media",
            size_bytes=16_000_000_000,
            removable=True,
            bus="USB",
            partitions=[
                Partition(
                    device="/dev/disk4s1",
                    size_bytes=15_900_000_000,
                    filesystem="MS-DOS FAT32",
                    label="PENDRIVE",
                    mountpoint="/Volumes/PENDRIVE",
                )
            ],
        )
        system = Drive(
            id="/dev/disk0",
            display="/dev/disk0",
            name="APPLE SSD AP0512Q",
            size_bytes=512_000_000_000,
            removable=False,
            bus="PCI-Express",
            is_system=True,
            partitions=[
                Partition(
                    device="/dev/disk0s1",
                    size_bytes=512_000_000_000,
                    filesystem="APFS",
                    label="Macintosh HD",
                    mountpoint="/",
                )
            ],
        )
    else:
        usb = Drive(
            id="/dev/sdb",
            display="/dev/sdb",
            name="SanDisk Cruzer Blade",
            size_bytes=16_000_000_000,
            removable=True,
            bus="USB",
            partitions=[
                Partition(
                    device="/dev/sdb1",
                    size_bytes=15_900_000_000,
                    filesystem="vfat",
                    label="PENDRIVE",
                    mountpoint="/media/lp/PENDRIVE",
                )
            ],
        )
        system = Drive(
            id="/dev/nvme0n1",
            display="/dev/nvme0n1",
            name="Samsung SSD 980 PRO 1TB",
            size_bytes=1_000_204_886_016,
            removable=False,
            bus="NVME",
            is_system=True,
            partitions=[
                Partition(
                    device="/dev/nvme0n1p2",
                    size_bytes=999_000_000_000,
                    filesystem="ext4",
                    label=None,
                    mountpoint="/",
                )
            ],
        )
    return [usb, system]


class DemoBackend(Backend):
    """Usa o plano real do sistema escolhido, mas simula a execução."""

    def __init__(self, real: Backend) -> None:
        self.real = real
        self.key = real.key
        self.title = real.title
        self._result: Dict[str, Tuple[str, str]] = {}

    def preflight(self) -> List[str]:
        return []

    def problems(self, drive: Drive, fs_key: str) -> List[str]:
        return []

    def list_drives(self) -> List[Drive]:
        drives = fake_drives(self.key)
        for drive in drives:
            if drive.id in self._result:
                fs_key, label = self._result[drive.id]
                drive.partitions = [
                    Partition(
                        device=self._partition_device(drive),
                        size_bytes=drive.size_bytes,
                        filesystem=fs_key,
                        label=label,
                        mountpoint=None,
                    )
                ]
        return drives

    def _partition_device(self, drive: Drive) -> str:
        if self.key == "windows":
            return "E:"
        if self.key == "macos":
            suffix = "s1" if not drive.id[-1:].isdigit() else "s1"
            return drive.id + suffix
        return drive.id + ("p1" if drive.id[-1:].isdigit() else "1")

    def build_plan(self, drive: Drive, fs_key: str, label: str) -> FormatPlan:
        plan = self.real.build_plan(drive, fs_key, label)
        plan.notes = ["modo demonstração: nenhum comando será executado de verdade"] + plan.notes
        return plan

    # ------------------------------------------------------------------ #
    def execute(self, plan: FormatPlan, dry_run: bool = False) -> bool:
        total = len(plan.steps)
        for index, step in enumerate(plan.steps, 1):
            ui.step(index, total, step.title)
            ui.command(step.preview())
            if dry_run:
                time.sleep(0.15)
                continue
            for line in self._fake_output(step, plan):
                ui.output(line)
                time.sleep(0.35)
            time.sleep(0.25)
        if not dry_run:
            self._result[plan.drive.id] = (plan.filesystem, plan.label)
        return True

    def _fake_output(self, step: Step, plan: FormatPlan) -> List[str]:
        title = step.title.lower()
        device = plan.drive.display
        label = plan.label
        fs = plan.filesystem

        if "desmont" in title:
            return ["desmontando volumes…", "volumes desmontados com sucesso"]

        if "recarregar" in title:
            return ["tabela de partições relida pelo kernel"]

        if "sincron" in title:
            return ["dados gravados e sincronizados com o dispositivo"]

        if "assinatura" in title or "limpar" in title:
            return [
                f"{device}: 2 bytes foram apagados em 0x1fe",
                f"{device}: assinatura da tabela de partições removida",
                f"{device}: limpeza concluída",
            ]

        if "format" in title or "apagar o disco" in title:
            if self.key == "macos":
                return [
                    "Unmounting disk",
                    "Erasing",
                    "Creating partition map",
                    "Formatting disk volume",
                    f"Finished erase: {label} ({fs})",
                ]
            return [
                f"criando sistema de arquivos {fs} com rótulo {label}…",
                "gravando setor de boot e tabela de alocação…",
                "formatando estrutura de diretórios…",
                "concluído",
            ]

        if "parti" in title:
            return [
                "criando tabela de partições msdos…",
                "criando partição primária de 1MiB até 100% do disco…",
                "nova partição detectada pelo sistema",
            ]

        return ["ok"]
