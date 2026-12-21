"""Estruturas de dados usadas por todo o programa."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Partition:
    """Uma partição existente dentro de um dispositivo."""

    device: str
    size_bytes: int = 0
    filesystem: Optional[str] = None
    label: Optional[str] = None
    mountpoint: Optional[str] = None


@dataclass
class Drive:
    """Um disco físico (pendrive, HD externo, SSD interno...)."""

    id: str                      # identificador usado pelo backend (ex.: "3", "/dev/sdb")
    display: str                 # nome amigável mostrado ao usuário
    name: str                    # modelo do fabricante
    size_bytes: int
    removable: bool
    bus: str = ""
    is_system: bool = False
    partitions: List[Partition] = field(default_factory=list)

    @property
    def current_label(self) -> Optional[str]:
        for part in self.partitions:
            if part.label:
                return part.label
        return None

    @property
    def current_filesystem(self) -> Optional[str]:
        for part in self.partitions:
            if part.filesystem:
                return part.filesystem
        return None


@dataclass
class Step:
    """Um passo do plano de formatação.

    Pode ser um comando direto (``argv``) ou um script (``script`` + ``shell``).
    """

    title: str
    argv: Optional[List[str]] = None
    script: Optional[str] = None
    shell: Optional[str] = None      # "powershell" ou "sh"
    summary: Optional[str] = None    # texto curto mostrado no resumo

    def preview(self) -> str:
        if self.summary:
            return self.summary
        if self.argv:
            return " ".join(_quote(arg) for arg in self.argv)
        if self.shell and self.script:
            first = self.script.strip().splitlines()[0]
            return f"{self.shell}: {first}"
        return self.title


def _quote(arg: str) -> str:
    if not arg or any(char in arg for char in ' \t"\''):
        return '"' + arg.replace('"', '\\"') + '"'
    return arg


@dataclass
class FormatPlan:
    """Tudo que será executado, montado antes de qualquer alteração real."""

    platform: str
    drive: Drive
    filesystem: str
    label: str
    steps: List[Step] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
