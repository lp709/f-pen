"""Backend do Linux: lsblk + parted + wipefs + mkfs.*"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from typing import List

from ..fs_types import FILESYSTEMS
from ..models import Drive, FormatPlan, Partition, Step
from .base import Backend, BackendError

CRITICAL_MOUNTS = {"/", "/boot", "/boot/efi", "/home", "/usr", "/var", "/etc", "/opt"}

MKFS = {
    "fat32": "mkfs.vfat",
    "exfat": "mkfs.exfat",
    "ntfs": "mkfs.ntfs",
    "ext4": "mkfs.ext4",
}

PARTED_TYPE = {
    "fat32": "fat32",
    "exfat": "fat32",
    "ntfs": "ntfs",
    "ext4": "ext4",
}


def _run(argv: List[str]) -> str:
    process = subprocess.run(
        argv, capture_output=True, text=True, errors="replace"
    )
    if process.returncode != 0:
        detail = (process.stderr or process.stdout or "").strip()
        raise BackendError(f"{' '.join(argv)} falhou: {detail}")
    return process.stdout


def _is_root() -> bool:
    geteuid = getattr(os, "geteuid", None)
    return bool(geteuid and geteuid() == 0)


def _try_run(argv: List[str]) -> str:
    try:
        return _run(argv)
    except Exception:
        return ""


def _exfat_label_flag() -> str:
    """exfatprogs usa -L; exfat-utils (antigo) usa -n."""

    output = _try_run(["mkfs.exfat", "-V"]).lower()
    return "-L" if "exfatprogs" in output else "-n"


class LinuxBackend(Backend):
    key = "linux"
    title = "Linux"

    # ------------------------------------------------------------------ #
    def preflight(self) -> List[str]:
        if not sys.platform.startswith("linux"):
            return ["o backend do Linux só funciona em uma máquina Linux"]
        problems: List[str] = []
        if not _is_root() and shutil.which("sudo") is None:
            problems.append(
                "é preciso ser root (ou ter 'sudo' instalado) para formatar dispositivos"
            )
        for tool in ("lsblk", "parted", "wipefs"):
            if shutil.which(tool) is None:
                problems.append(f"programa obrigatório não encontrado: {tool}")
        return problems

    def problems(self, drive: Drive, fs_key: str) -> List[str]:
        issues: List[str] = []
        tool = MKFS[fs_key]
        if shutil.which(tool) is None:
            package = {
                "mkfs.vfat": "dosfstools",
                "mkfs.exfat": "exfatprogs (ou exfat-utils)",
                "mkfs.ntfs": "ntfs-3g",
                "mkfs.ext4": "e2fsprogs",
            }[tool]
            issues.append(f"falta o programa '{tool}'. Instale o pacote {package}.")
        return issues

    @property
    def priv(self) -> List[str]:
        return [] if _is_root() else ["sudo"]

    # ------------------------------------------------------------------ #
    def list_drives(self) -> List[Drive]:
        raw = _run(
            [
                "lsblk",
                "-J",
                "-b",
                "-o",
                "NAME,PATH,TYPE,SIZE,RM,TRAN,MODEL,MOUNTPOINT,FSTYPE,LABEL,PKNAME",
            ]
        )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise BackendError(f"não foi possível ler a saída do lsblk: {exc}") from exc

        root_disk = self._root_disk()
        drives: List[Drive] = []

        for dev in data.get("blockdevices", []):
            if dev.get("type") != "disk":
                continue

            partitions: List[Partition] = []
            for child in dev.get("children") or []:
                if child.get("type") != "part":
                    continue
                partitions.append(
                    Partition(
                        device=child.get("path") or f"/dev/{child.get('name')}",
                        size_bytes=int(child.get("size") or 0),
                        filesystem=child.get("fstype") or None,
                        label=child.get("label") or None,
                        mountpoint=child.get("mountpoint") or None,
                    )
                )

            is_system = dev.get("name") == root_disk or any(
                part.mountpoint in CRITICAL_MOUNTS for part in partitions
            )
            bus = (dev.get("tran") or "").upper()
            removable = bool(dev.get("rm")) or bus == "USB"

            drives.append(
                Drive(
                    id=dev.get("path") or f"/dev/{dev.get('name')}",
                    display=dev.get("path") or f"/dev/{dev.get('name')}",
                    name=(dev.get("model") or "Dispositivo desconhecido").strip(),
                    size_bytes=int(dev.get("size") or 0),
                    removable=removable,
                    bus=bus,
                    is_system=is_system,
                    partitions=partitions,
                )
            )
        return drives

    def _root_disk(self) -> str:
        source = _try_run(["findmnt", "-no", "SOURCE", "/"]).strip()
        if not source.startswith("/dev/"):
            return ""
        return _try_run(["lsblk", "-no", "PKNAME", source]).strip()

    # ------------------------------------------------------------------ #
    def build_plan(self, drive: Drive, fs_key: str, label: str) -> FormatPlan:
        fs = FILESYSTEMS[fs_key]
        device = drive.id
        partition = device + ("p1" if device[-1:].isdigit() else "1")

        targets = [part.device for part in drive.partitions if part.device] or [partition]
        umount_script = "\n".join(
            f"umount {shlex.quote(target)} 2>/dev/null || true" for target in targets
        )

        steps = [
            Step(
                "Desmontar as partições do pendrive",
                script=umount_script,
                shell="sh",
                summary="umount " + " ".join(targets),
            ),
            Step(
                "Apagar assinaturas antigas (tabela de partições, sistemas de arquivos)",
                argv=self.priv + ["wipefs", "-a", device],
            ),
            Step(
                "Criar a tabela de partições e uma partição usando todo o espaço",
                argv=self.priv
                + [
                    "parted",
                    "-s",
                    device,
                    "mklabel",
                    "msdos",
                    "mkpart",
                    "primary",
                    PARTED_TYPE[fs_key],
                    "1MiB",
                    "100%",
                ],
            ),
            Step(
                "Recarregar a tabela de partições no kernel",
                argv=self.priv
                + (
                    ["partprobe", device]
                    if shutil.which("partprobe")
                    else ["blockdev", "--rereadpt", device]
                ),
            ),
            Step(
                f"Formatar a partição como {fs.name} com o rótulo {label}",
                argv=self.priv + self._mkfs(fs_key, label, partition),
            ),
            Step("Sincronizar os dados com o dispositivo", argv=["sync"]),
        ]

        notes = [
            "a tabela de partições criada é MBR (msdos), a mais compatível com pendrives",
            "o comando 'sync' garante que tudo foi gravado antes de remover o pendrive",
        ]
        if not _is_root():
            notes.append("os comandos serão executados com 'sudo' (pode pedir sua senha)")
        if fs_key in ("fat32", "exfat"):
            notes.append("o rótulo é gravado em maiúsculas pelo próprio mkfs")

        return FormatPlan(
            platform=self.key,
            drive=drive,
            filesystem=fs_key,
            label=label,
            steps=steps,
            notes=notes,
        )

    def _mkfs(self, fs_key: str, label: str, partition: str) -> List[str]:
        if fs_key == "fat32":
            return ["mkfs.vfat", "-F", "32", "-n", label, partition]
        if fs_key == "exfat":
            return ["mkfs.exfat", _exfat_label_flag(), label, partition]
        if fs_key == "ntfs":
            return ["mkfs.ntfs", "-f", "-L", label, partition]
        if fs_key == "ext4":
            return ["mkfs.ext4", "-F", "-L", label, partition]
        raise BackendError(f"formato não suportado no Linux: {fs_key}")
