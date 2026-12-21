"""Catálogo de sistemas de arquivos e a lógica de recomendação."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple


@dataclass(frozen=True)
class Filesystem:
    key: str
    name: str
    max_label: int
    supported_on: FrozenSet[str]
    max_file_size: str
    hint: str          # linha curta usada no menu
    summary: str       # explicação mostrada depois da escolha


FILESYSTEMS: Dict[str, Filesystem] = {
    "exfat": Filesystem(
        key="exfat",
        name="exFAT",
        max_label=11,
        supported_on=frozenset({"windows", "linux", "macos"}),
        max_file_size="sem limite de 4 GB",
        hint="Windows, macOS e Linux · arquivos de qualquer tamanho",
        summary=(
            "exFAT é o formato padrão para pendrives modernos: funciona no Windows, "
            "no macOS e no Linux e não tem o limite de 4 GB por arquivo do FAT32."
        ),
    ),
    "fat32": Filesystem(
        key="fat32",
        name="FAT32",
        max_label=11,
        supported_on=frozenset({"windows", "linux", "macos"}),
        max_file_size="até 4 GB por arquivo",
        hint="compatibilidade máxima · rádios, TVs e consoles antigos",
        summary=(
            "FAT32 é o formato mais compatível que existe: praticamente todo aparelho "
            "lê. A desvantagem é que nenhum arquivo pode passar de 4 GB."
        ),
    ),
    "ntfs": Filesystem(
        key="ntfs",
        name="NTFS",
        max_label=32,
        supported_on=frozenset({"windows", "linux"}),
        max_file_size="sem limite de 4 GB",
        hint="padrão do Windows · no macOS só leitura",
        summary=(
            "NTFS é o sistema nativo do Windows, com journaling e permissões. "
            "No macOS o pendrive abre apenas para leitura."
        ),
    ),
    "ext4": Filesystem(
        key="ext4",
        name="ext4",
        max_label=16,
        supported_on=frozenset({"linux"}),
        max_file_size="sem limite de 4 GB",
        hint="só Linux · rápido e com journaling",
        summary=(
            "ext4 é o sistema nativo do Linux. É rápido e seguro, mas o Windows "
            "não lê sem instalar programas extras."
        ),
    ),
    "apfs": Filesystem(
        key="apfs",
        name="APFS",
        max_label=27,
        supported_on=frozenset({"macos"}),
        max_file_size="sem limite de 4 GB",
        hint="só macOS · sistema nativo da Apple",
        summary=(
            "APFS é o sistema nativo do macOS. Só é lido em Macs; use exFAT "
            "se o pendrive também vai no Windows ou no Linux."
        ),
    ),
}

# Ordem em que os formatos aparecem no menu.
ORDER = ["exfat", "fat32", "ntfs", "ext4", "apfs"]


def supported(fs_key: str, platform: str) -> bool:
    return platform in FILESYSTEMS[fs_key].supported_on


def recommendation(platform: str, size_bytes: int) -> Tuple[str, str]:
    """Devolve (chave do formato recomendado, motivo em português)."""

    gib = size_bytes / (1024 ** 3)

    if gib <= 4.5:
        return (
            "fat32",
            "o pendrive é pequeno (até ~4 GB): o FAT32 entrega a maior compatibilidade "
            "e o limite de 4 GB por arquivo praticamente não atrapalha.",
        )

    if platform == "windows":
        return (
            "exfat",
            "exFAT é o formato usado pelo Windows para pendrives e também funciona "
            "no macOS e no Linux, sem o limite de 4 GB do FAT32.",
        )

    if platform == "macos":
        return (
            "exfat",
            "exFAT é o formato que o macOS usa em pendrives e é lido no Windows e no "
            "Linux. Escolha APFS apenas se o pendrive for exclusivo de Macs.",
        )

    return (
        "exfat",
        "exFAT é lido e gravado no Linux, no Windows e no macOS. Se o pendrive for "
        "usado só no Linux, o ext4 é mais rápido e mais seguro.",
    )
