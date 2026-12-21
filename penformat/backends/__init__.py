"""Fábrica de backends por sistema operacional."""

from __future__ import annotations

from .base import Backend, BackendError
from .demo import DemoBackend
from .linux import LinuxBackend
from .macos import MacOSBackend
from .windows import WindowsBackend

BACKENDS = {
    "windows": WindowsBackend,
    "linux": LinuxBackend,
    "macos": MacOSBackend,
}


def make_backend(platform: str) -> Backend:
    try:
        return BACKENDS[platform]()
    except KeyError as exc:
        raise BackendError(f"sistema operacional desconhecido: {platform}") from exc


__all__ = [
    "Backend",
    "BackendError",
    "DemoBackend",
    "make_backend",
    "BACKENDS",
]
