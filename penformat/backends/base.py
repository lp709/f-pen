"""Base comum dos backends (execução de passos com saída ao vivo)."""

from __future__ import annotations

import os
import subprocess
import tempfile
from typing import List, Optional

from .. import ui
from ..models import Drive, FormatPlan, Step


class BackendError(RuntimeError):
    """Erro previsto, com mensagem amigável para o usuário."""


class Backend:
    key = ""
    title = ""

    # ------------------------------------------------------------------ #
    # contrato
    # ------------------------------------------------------------------ #
    def preflight(self) -> List[str]:
        """Problemas que impedem o funcionamento (privilégios, ferramentas)."""
        return []

    def problems(self, drive: Drive, fs_key: str) -> List[str]:
        """Problemas específicos da combinação dispositivo + formato."""
        return []

    def list_drives(self) -> List[Drive]:
        raise NotImplementedError

    def build_plan(self, drive: Drive, fs_key: str, label: str) -> FormatPlan:
        raise NotImplementedError

    # ------------------------------------------------------------------ #
    # execução
    # ------------------------------------------------------------------ #
    def execute(self, plan: FormatPlan, dry_run: bool = False) -> bool:
        total = len(plan.steps)
        for index, step in enumerate(plan.steps, 1):
            ui.step(index, total, step.title)
            ui.command(step.preview())
            if dry_run:
                continue
            code = self._run(step)
            if code != 0:
                ui.err(f"o passo {index} falhou (código {code}). Nada mais será feito.")
                return False
        return True

    def _run(self, step: Step) -> int:
        if step.argv:
            return self._stream(step.argv)

        if step.shell == "powershell":
            path = _write_temp(step.script or "", ".ps1")
            try:
                return self._stream(
                    [
                        _powershell(),
                        "-NoProfile",
                        "-NonInteractive",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        path,
                    ]
                )
            finally:
                _safe_unlink(path)

        if step.shell == "sh":
            path = _write_temp(step.script or "", ".sh")
            try:
                return self._stream(["/bin/sh", path])
            finally:
                _safe_unlink(path)

        ui.err(f"passo sem comando: {step.title}")
        return 1

    def _stream(self, argv: List[str]) -> int:
        try:
            process = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except FileNotFoundError:
            ui.err(f"comando não encontrado: {argv[0]}")
            return 127
        except OSError as exc:
            ui.err(f"não foi possível executar {argv[0]}: {exc}")
            return 126

        assert process.stdout is not None
        for line in process.stdout:
            ui.output(line.rstrip("\r\n"))
        return process.wait()


# --------------------------------------------------------------------------- #
# utilitários
# --------------------------------------------------------------------------- #
def _powershell() -> str:
    return os.environ.get("POWERSHELL_BIN", "powershell")


def _write_temp(content: str, suffix: str) -> str:
    handle = tempfile.NamedTemporaryFile(
        "w",
        suffix=suffix,
        delete=False,
        encoding="utf-8-sig",
        newline="\n",
    )
    with handle:
        handle.write(content)
    return handle.name


def _safe_unlink(path: Optional[str]) -> None:
    if not path:
        return
    try:
        os.unlink(path)
    except OSError:
        pass


def quote_ps(text: str) -> str:
    """Escapa um texto para uso dentro de uma string '...' do PowerShell."""
    return text.replace("'", "''")
