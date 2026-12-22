"""One-shot scan: structure, trailing data, strings and LSB candidates.

This is the pipeline the CLI and (later) the dashboard both call, so a result
looks the same whether it came from a terminal or the UI.
"""
from __future__ import annotations

import hashlib

from . import sniff
from .analysis import channels, lsb, strings
from .errors import CapExceeded, UnsupportedFormat
from .formats import jpeg, png

MAX_BYTES = 64 * 1024 * 1024


def scan_bytes(raw: bytes, name: str = "<bytes>", *, max_bit: int = 2,
               limit: int = 5, include_lsb: bool = True) -> dict:
    """Analyse one image. Raises a typed error rather than returning partial data."""
    if len(raw) > MAX_BYTES:
        raise CapExceeded(f"{len(raw)} bytes exceeds the {MAX_BYTES}-byte input cap")

    fmt = sniff.sniff(raw)
    if fmt not in sniff.SUPPORTED:
        raise UnsupportedFormat(f"cannot fully parse {fmt} content")

    result: dict = {
        "name": name,
        "size": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "format": fmt,
        "extension_warning": sniff.extension_mismatch(name, fmt),
        "structure": {},
        "trailing": {"offset": 0, "length": 0},
        "pixels": {},
        "strings": [],
        "lsb": [],
        "lsb_evaluated": 0,
    }

    if fmt == "PNG":
        parsed = png.parse(raw)
    else:
        parsed = jpeg.parse(raw)
    result["structure"] = parsed
    result["trailing"] = {
        "offset": parsed["container_end"],
        "length": parsed["trailing_bytes"],
    }

    image = channels.load(raw)
    result["pixels"] = {
        "width": image.width,
        "height": image.height,
        "mode": image.mode,
    }

    result["strings"] = strings.scan(raw, limit=limit)["results"]

    if include_lsb:
        sweep = lsb.sweep(channels.split(image), max_bit=max_bit, limit=limit)
        result["lsb"] = sweep["candidates"]
        result["lsb_evaluated"] = sweep["evaluated"]

    return result


def render_text(result: dict) -> str:
    """Deterministic plain-text rendering; the JSON report writer reuses the dict."""
    lines = [
        f"file      : {result['name']}",
        f"size      : {result['size']} bytes",
        f"sha256    : {result['sha256']}",
        f"format    : {result['format']}",
    ]
    if result["extension_warning"]:
        lines.append(f"warning   : {result['extension_warning']}")

    pixels = result["pixels"]
    if pixels:
        lines.append(f"pixels    : {pixels['width']}x{pixels['height']} {pixels['mode']}")

    structure = result["structure"]
    if result["format"] == "PNG":
        failures = structure.get("crc_failures") or []
        lines.append(
            f"structure : {len(structure.get('chunks', []))} chunks, "
            f"crc failures: {', '.join(failures) if failures else 'none'}")
    else:
        frame = structure.get("frame") or {}
        lines.append(
            f"structure : {len(structure.get('segments', []))} segments, "
            f"scans: {structure.get('scans', 0)}, "
            f"progressive: {bool(frame.get('progressive'))}")

    trailing = result["trailing"]
    if trailing["length"]:
        lines.append(
            f"trailing  : {trailing['length']} bytes at offset {trailing['offset']}")
    else:
        lines.append("trailing  : none")

    hits = result["strings"]
    lines.append(f"strings   : {len(hits)} shown")
    for hit in hits:
        lines.append(
            f"  [{hit['score']:.2f}] offset={hit['offset']} shift={hit['bit_shift']} "
            f"{hit['encoding']} {hit['text'][:60]}")

    if result["lsb"]:
        lines.append(
            f"lsb       : {len(result['lsb'])} shown of "
            f"{result['lsb_evaluated']} configurations")
        for candidate in result["lsb"]:
            lines.append(
                f"  [{candidate['score']:.2f}] {candidate['label']:32s} "
                f"{candidate['preview'][:48]}")
    elif result["lsb_evaluated"]:
        lines.append("lsb       : no candidate above threshold")

    return "\n".join(lines)
