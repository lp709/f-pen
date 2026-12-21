"""Regras de nome (rótulo) de cada sistema de arquivos."""

from __future__ import annotations

import re

from .fs_types import Filesystem

FORBIDDEN = set('\\/:*?"<>|')
DEFAULT_LABEL = "PENDRIVE"


def sanitize(label: str, fs: Filesystem) -> str:
    """Limpa o nome digitado e encaixa nas regras do sistema escolhido."""

    text = label.strip()
    text = "".join(ch for ch in text if ch not in FORBIDDEN and ord(ch) >= 32)
    text = re.sub(r"\s+", " ", text).strip()
    text = text[: fs.max_label].strip()
    return text or DEFAULT_LABEL[: fs.max_label]


def problems(label: str, fs: Filesystem) -> list[str]:
    """Lista de problemas que impedem usar esse nome (vazia = nome válido)."""

    issues: list[str] = []

    if not label:
        issues.append("o nome não pode ficar vazio")

    if len(label) > fs.max_label:
        issues.append(
            f"o {fs.name} aceita no máximo {fs.max_label} caracteres "
            f"(o nome tem {len(label)})"
        )

    bad = sorted({ch for ch in label if ch in FORBIDDEN or ord(ch) < 32})
    if bad:
        issues.append("remova os caracteres " + " ".join(repr(ch) for ch in bad))

    if label != label.strip():
        issues.append("o nome não pode começar nem terminar com espaço")

    return issues
