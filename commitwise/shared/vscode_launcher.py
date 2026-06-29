from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def code_cli_path() -> str | None:
    return shutil.which("code")


def launch_path(path: Path) -> dict[str, Any]:
    cli = code_cli_path()
    if cli is None:
        return {
            "launched": False,
            "reason": "code_cli_not_found",
            "path": str(path),
        }

    try:
        subprocess.Popen([cli, str(path)])
    except OSError as exc:
        return {
            "launched": False,
            "reason": type(exc).__name__,
            "path": str(path),
        }

    return {
        "launched": True,
        "reason": "ok",
        "path": str(path),
    }
