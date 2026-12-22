"""Command line entry point."""
from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .errors import StegoForgeError
from .scan import render_text, scan_bytes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stegoforge",
        description="Local image steganography and forensics toolkit for CTF triage.",
    )
    parser.add_argument("--version", action="version", version=f"stegoforge {__version__}")
    sub = parser.add_subparsers(dest="command")

    scan = sub.add_parser(
        "scan", help="one-shot triage: structure, strings and LSB candidates")
    scan.add_argument("path", type=Path)
    scan.add_argument("--max-bit", type=int, default=2, choices=list(range(8)),
                      metavar="N", help="highest LSB plane to sweep (default: 2)")
    scan.add_argument("--limit", type=int, default=5,
                      help="results shown per section (default: 5)")
    scan.add_argument("--no-lsb", action="store_true", help="skip the LSB sweep")

    ui = sub.add_parser("ui", help="open the local dashboard on 127.0.0.1")
    ui.add_argument("--port", type=int, default=0, help="port to bind (0 picks a free one)")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ui":
        print("dashboard is scheduled for phase P7; nothing to start yet", file=sys.stderr)
        return 3

    if args.command == "scan":
        try:
            result = scan_bytes(args.path.read_bytes(), str(args.path),
                                max_bit=args.max_bit, limit=args.limit,
                                include_lsb=not args.no_lsb)
        except OSError as exc:
            print(f"cannot read {args.path}: {exc}", file=sys.stderr)
            return 2
        except StegoForgeError as exc:
            print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        print(render_text(result))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
