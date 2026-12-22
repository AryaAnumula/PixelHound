"""Format detection from magic bytes.

Extensions lie constantly in CTF files, so the format is decided by content and
the extension is only ever used to *report* a mismatch.
"""
from __future__ import annotations

from pathlib import Path

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

# (magic, format, offset) — offset allows container signatures that are not at 0.
_SIGNATURES: tuple[tuple[bytes, str, int], ...] = (
    (PNG_MAGIC, "PNG", 0),
    (JPEG_MAGIC, "JPEG", 0),
    (b"GIF87a", "GIF", 0),
    (b"GIF89a", "GIF", 0),
    (b"BM", "BMP", 0),
    (b"II*\x00", "TIFF", 0),
    (b"MM\x00*", "TIFF", 0),
    (b"RIFF", "RIFF", 0),
    (b"\x00\x00\x01\x00", "ICO", 0),
)

SUPPORTED = frozenset({"PNG", "JPEG"})

_EXT_MAP = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".jpe": "JPEG",
    ".gif": "GIF",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".webp": "WEBP",
    ".ico": "ICO",
    ".avif": "AVIF",
}


def sniff(raw: bytes) -> str:
    """Return the container format implied by the first bytes, or ``"unknown"``.

    RIFF and WEBP share a header, so RIFF is disambiguated by the form type at
    offset 8.
    """
    if not raw:
        return "unknown"
    for magic, fmt, offset in _SIGNATURES:
        if raw[offset:offset + len(magic)] == magic:
            if fmt == "RIFF":
                form = raw[8:12]
                if form == b"WEBP":
                    return "WEBP"
                return "RIFF"
            return fmt
    return "unknown"


def extension_format(name: str | Path) -> str | None:
    """Format implied by a filename extension, if it is one we recognise."""
    return _EXT_MAP.get(Path(name).suffix.lower())


def extension_mismatch(name: str | Path, fmt: str) -> str | None:
    """Human-readable warning when the extension disagrees with the content."""
    expected = extension_format(name)
    if expected is None or fmt == "unknown":
        return None
    if expected == fmt or (expected == "WEBP" and fmt == "WEBP"):
        return None
    return f"extension suggests {expected} but content is {fmt}"


def is_supported(fmt: str) -> bool:
    """True when this build can fully parse the format."""
    return fmt in SUPPORTED
