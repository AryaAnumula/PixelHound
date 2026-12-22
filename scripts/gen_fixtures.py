"""Generate the fixture corpus deterministically.

Usage:
    python scripts/gen_fixtures.py [--out tests/fixtures/generated]

The corpus is built in memory from a fixed seed, never downloaded, so a clean
checkout can reproduce it and the hashes in ``manifest.json`` are stable for a
given Pillow version.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.fixtures import builders  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "tests" / "fixtures" / "generated"))
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    corpus = builders.build_corpus()
    manifest = {}
    for name, raw in sorted(corpus.items()):
        (out / name).write_bytes(raw)
        manifest[name] = {
            "size": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }

    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    for name, meta in manifest.items():
        print(f"{name:20s} {meta['size']:>7d} bytes  {meta['sha256'][:12]}")
    print(f"\n{len(manifest)} fixtures -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
