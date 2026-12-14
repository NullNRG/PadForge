"""PadForge entry point.

    padforge            # GUI
    python -m padforge  # same
"""

from __future__ import annotations

import argparse
import sys


def main(argv=None):
    from . import __version__
    from .app import PadForgeApp

    ap = argparse.ArgumentParser(prog="padforge",
                                 description="CH57x/CH55x macropad suite")
    ap.add_argument("--version", action="version",
                    version=f"PadForge {__version__}")
    ap.add_argument("--cli", metavar="SCRIPT", nargs="?",
                    help="delegate to scripts/flash_cli.py (headless)")
    args, rest = ap.parse_known_args(argv)

    if args.cli is not None:
        from .cli_bridge import run_cli
        return run_cli(args.cli, rest)

    app = PadForgeApp()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())