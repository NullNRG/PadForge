"""Bridge: `padforge --cli flash_cli ...` runs scripts/flash_cli.py."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path


def run_cli(script: str, rest: list) -> int:
    path = Path(__file__).resolve().parent.parent / "scripts" / script
    if not path.exists():
        print(f"no such script: {path}", file=sys.stderr)
        return 1
    sys.argv = [str(path), *rest]
    runpy.run_path(str(path), run_name="__main__")
    return 0