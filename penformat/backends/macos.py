"""Backend do macOS: diskutil list / diskutil eraseDisk."""

from __future__ import annotations

import plistlib
import shutil
import subprocess
import sys
from typing import Dict, List, Tuple

from ..fs_types import FILESYSTEMS
from ..models import Drive, FormatPlan, Partition, Step
from .base import Backend, BackendError

# fs_key -> (nome do formato no diskutil, esquema de partições)
DISKUTIL_FORMATS: Dict[str, Tuple[str, str]] = {
    "exfat": ("ExFAT", "GPT"),
    "fat32": ("MS-DOS", "MBR"),
    "apfs": ("APFS", "GPT"),
}


def _run_plist(argv: List[str]) -> dict:
    process = subprocess.run(argv, capture_output=True)
    if process.returncode != 0:
        detail = process.stderr.decode("utf-8", "replace").strip()
        raise BackendError(f"{' '.join(argv)} falhou: {detail}")
    try:
        return plistlib.loads(process.stdout)
    except Exception as exc:
        raise BackendError(f"resposta inesperada de {' '.join(argv)}: {exc}") from exc


class MacOSBackend(Backend):
    key = "macos"
    title = "macOS"

    def preflight(self) -> List[str]:
        if sys.platform != "darwin":
            return ["o backend do macOS só funciona em uma máquina macOS"]
        problems: List[str] = []
        if shutil.which("diskutil") is None:
            problems.append("programa obrigatório não encontrado: diskutil")
        return problems

    # ------------------------------------------------------------------ #
    def list_drives(self) -> List[Drive]:
        listing = _run_plist(["diskutil", "list", "-plist"])
        drives: List[Drive] = []

        for whole in listing.get("AllDisksAndPartitions", []):
            identifier = whole.get("DeviceIdentifier")
            if not identifier:
                continue

            info = _run_plist(["diskutil", "info", "-plist", identifier])

            partitions: List[Partition] = []
            for part in whole.get("Partitions", []):
                partitions.append(
                    Partition(
                        device=f"/dev/{part.get('DeviceIdentifier', '?')}",
                        size_bytes=int(part.get("Size") or 0),
                        filesystem=part.get("Content") or None,
                        label=part.get("VolumeName") or None,
                        mountpoint=part.get("MountPoint") or None,
                    )
                )

            internal = bool(info.get("Internal"))
            removable = bool(info.get("RemovableMedia")) or not internal

            drives.append(
                Drive(
                    id=f"/dev/{identifier}",
                    display=f"/dev/{identifier}",
                    name=str(
                        info.get("MediaName")
                        or info.get("IORegistryEntryName")
                        or "Disco desconhecido"
                    ),
                    size_bytes=int(info.get("Size") or whole.get("Size") or 0),
                    removable=removable,
                    bus=str(info.get("BusProtocol") or ""),
                    is_system=internal and not bool(info.get("RemovableMedia")),
                    partitions=partitions,
                )
            )

        return drives

    # ------------------------------------------------------------------ #
    def build_plan(self, drive: Drive, fs_key: str, label: str) -> FormatPlan:
        fs = FILESYSTEMS[fs_key]
        fmt, layout = DISKUTIL_FORMATS[fs_key]

        steps = [
            Step(
                "Desmontar o volume por completo",
                argv=["diskutil", "unmountDisk", "force", drive.id],
            ),
            Step(
                f"Apagar o disco e criar {fmt} com o rótulo {label}",
                argv=["diskutil", "eraseDisk", fmt, label, layout, drive.id],
            ),
        ]

        notes = [
            f"o macOS usa o esquema de partições {layout} para {fs.name}",
            "o diskutil apaga todas as partições e recria o volume em um único passo",
        ]
        if fs_key == "fat32":
            notes.append("no macOS o FAT32 aparece como 'MS-DOS (FAT)'")

        return FormatPlan(
            platform=self.key,
            drive=drive,
            filesystem=fs_key,
            label=label,
            steps=steps,
            notes=notes,
        )
