"""Tests for magic-byte sniffing."""
from __future__ import annotations

import pytest

from stegoforge import errors, sniff


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8, "PNG"),
        (b"\xff\xd8\xff\xe0" + b"\x00" * 8, "JPEG"),
        (b"GIF89a" + b"\x00" * 8, "GIF"),
        (b"BM" + b"\x00" * 8, "BMP"),
        (b"II*\x00" + b"\x00" * 8, "TIFF"),
        (b"RIFF\x00\x00\x00\x00WEBP" + b"\x00", "WEBP"),
        (b"RIFF\x00\x00\x00\x00WAVE" + b"\x00", "RIFF"),
        (b"not an image at all", "unknown"),
    ],
)
def test_sniff_formats(head: bytes, expected: str) -> None:
    assert sniff.sniff(head) == expected


def test_sniff_empty() -> None:
    assert sniff.sniff(b"") == "unknown"


def test_supported_set() -> None:
    assert sniff.is_supported("PNG")
    assert sniff.is_supported("JPEG")
    assert not sniff.is_supported("GIF")


def test_extension_matches() -> None:
    assert sniff.extension_mismatch("challenge.png", "PNG") is None
    assert sniff.extension_mismatch("challenge.jpg", "JPEG") is None
    assert sniff.extension_mismatch("challenge.JPEG", "JPEG") is None


def test_extension_mismatch_is_reported() -> None:
    warning = sniff.extension_mismatch("challenge.png", "JPEG")
    assert warning is not None
    assert "PNG" in warning and "JPEG" in warning


def test_unknown_extension_is_not_a_mismatch() -> None:
    assert sniff.extension_mismatch("challenge.bin", "PNG") is None


def test_error_hierarchy() -> None:
    for exc in (errors.UnsupportedFormat, errors.TruncatedStructure,
                errors.CapExceeded, errors.ToolFailure):
        assert issubclass(exc, errors.StegoForgeError)
