"""Backend do Windows: Get-Disk / New-Partition / Format-Volume."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Dict, List, Optional

from ..fs_types import FILESYSTEMS
from ..models import Drive, FormatPlan, Partition, Step
from .base import Backend, BackendError, quote_ps

LIST_SCRIPT = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$items = @()
foreach ($d in (Get-Disk | Sort-Object Number)) {
    $parts = @()
    foreach ($p in @(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue)) {
        $letter = $p.DriveLetter
        $device = "Particao $($p.PartitionNumber)"
        $mount = $null
        $fs = $null
        $label = $null
        if ($letter) {
            $device = "$letter" + ":"
            $mount = "$letter" + ":\"
            $vol = Get-Volume -DriveLetter $letter -ErrorAction SilentlyContinue
            if ($vol) {
                $fs = [string]$vol.FileSystem
                $label = [string]$vol.FileSystemLabel
            }
        }
        $parts += [pscustomobject]@{
            device     = $device
            mountpoint = $mount
            size       = [int64]$p.Size
            filesystem = $fs
            label      = $label
        }
    }
    $items += [pscustomobject]@{
        id         = [string]$d.Number
        display    = "Disco $($d.Number)"
        name       = [string]$d.FriendlyName
        size       = [int64]$d.Size
        bus        = [string]$d.BusType
        is_system  = [bool]($d.IsSystem -or $d.IsBoot)
        partitions = @($parts)
    }
}
ConvertTo-Json -InputObject @($items) -Depth 6 -Compress
"""


def is_admin() -> bool:
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _run_powershell(script: str) -> str:
    handle = None
    try:
        import tempfile

        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".ps1", delete=False, encoding="utf-8-sig", newline="\n"
        )
        with handle:
            handle.write(script)
        process = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                handle.name,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    finally:
        if handle is not None:
            try:
                os.unlink(handle.name)
            except OSError:
                pass

    if process.returncode != 0:
        detail = (process.stderr or process.stdout or "").strip()
        raise BackendError(f"PowerShell falhou: {detail}")
    return process.stdout


class WindowsBackend(Backend):
    key = "windows"
    title = "Windows"

    def preflight(self) -> List[str]:
        if os.name != "nt":
            return ["o backend do Windows só funciona em uma máquina Windows"]
        problems: List[str] = []
        if not is_admin():
            problems.append(
                "abra o terminal como Administrador: o Windows exige privilégio "
                "elevado para limpar e formatar discos"
            )
        if shutil.which("powershell") is None:
            problems.append("PowerShell não encontrado no PATH")
        return problems

    def problems(self, drive: Drive, fs_key: str) -> List[str]:
        issues: List[str] = []
        if fs_key == "fat32" and drive.size_bytes > 32 * 1024 ** 3:
            issues.append(
                "o Windows não formata FAT32 acima de 32 GB. Escolha exFAT para "
                "este pendrive (ou formate pelo Linux/macOS)."
            )
        return issues

    # ------------------------------------------------------------------ #
    def list_drives(self) -> List[Drive]:
        raw = _run_powershell(LIST_SCRIPT).strip()
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise BackendError(f"não foi possível ler a lista de discos: {exc}") from exc

        if isinstance(data, dict):
            data = [data]

        drives: List[Drive] = []
        for item in data:
            partitions = [
                Partition(
                    device=str(part.get("device") or ""),
                    size_bytes=int(part.get("size") or 0),
                    filesystem=part.get("filesystem") or None,
                    label=part.get("label") or None,
                    mountpoint=part.get("mountpoint") or None,
                )
                for part in item.get("partitions") or []
            ]
            bus = str(item.get("bus") or "")
            drives.append(
                Drive(
                    id=str(item.get("id")),
                    display=str(item.get("display") or f"Disco {item.get('id')}"),
                    name=str(item.get("name") or "Disco desconhecido").strip(),
                    size_bytes=int(item.get("size") or 0),
                    removable=bus.lower() in ("usb", "sd", "mmc", "1394"),
                    bus=bus,
                    is_system=bool(item.get("is_system")),
                    partitions=partitions,
                )
            )
        return drives

    # ------------------------------------------------------------------ #
    def build_plan(self, drive: Drive, fs_key: str, label: str) -> FormatPlan:
        fs = FILESYSTEMS[fs_key]
        number = drive.id
        safe_label = quote_ps(label)

        reset = (
            f"Set-Disk -Number {number} -IsOffline $false -IsReadOnly $false "
            "-ErrorAction SilentlyContinue\n"
            f"Clear-Disk -Number {number} -RemoveData -RemoveOEM -Confirm:$false "
            "-ErrorAction SilentlyContinue"
        )

        create = (
            f"$disk = Get-Disk -Number {number}\n"
            f"if ($disk.PartitionStyle -eq 'RAW') {{\n"
            f"    Initialize-Disk -Number {number} -PartitionStyle MBR -Confirm:$false\n"
            f"}}\n"
            f"New-Partition -DiskNumber {number} -UseMaximumSize -AssignDriveLetter | Out-Null\n"
            f"Start-Sleep -Milliseconds 800"
        )

        format_script = (
            f"$part = Get-Partition -DiskNumber {number} | "
            f"Sort-Object PartitionNumber | Select-Object -First 1\n"
            f"if (-not $part) {{ throw 'particao nao encontrada no disco {number}' }}\n"
            f"Format-Volume -Partition $part -FileSystem '{fs.name}' "
            f"-NewFileSystemLabel '{safe_label}' -Confirm:$false -Force"
        )

        steps = [
            Step(
                "Limpar partições e assinaturas do disco",
                script=reset,
                shell="powershell",
                summary=f"Clear-Disk -Number {number} -RemoveData -RemoveOEM",
            ),
            Step(
                "Criar uma partição usando todo o espaço",
                script=create,
                shell="powershell",
                summary=f"New-Partition -DiskNumber {number} -UseMaximumSize -AssignDriveLetter",
            ),
            Step(
                f"Formatar como {fs.name} com o rótulo {label}",
                script=format_script,
                shell="powershell",
                summary=(
                    f"Format-Volume -FileSystem {fs.name} "
                    f"-NewFileSystemLabel '{label}' -Quick"
                ),
            ),
        ]

        notes = [
            "o Windows cria a tabela de partições MBR, que é a mais compatível",
            "a formatação é rápida (quick); não é uma verificação de setores",
        ]
        if fs_key == "ntfs":
            notes.append("NTFS mantém journaling; pode aparecer a pasta 'System Volume Information'")

        return FormatPlan(
            platform=self.key,
            drive=drive,
            filesystem=fs_key,
            label=label,
            steps=steps,
            notes=notes,
        )
