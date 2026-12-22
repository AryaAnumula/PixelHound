"""Tests for the PNG chunk parser."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from stegoforge import errors
from stegoforge.formats import png


def make_png(size=(4, 3), colour=(10, 20, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def raw() -> bytes:
    return make_png()


def test_parses_signature_and_ihdr(raw: bytes) -> None:
    result = png.parse(raw)
    assert result["format"] == "PNG"
    assert result["ihdr"]["width"] == 4
    assert result["ihdr"]["height"] == 3
    assert result["ihdr"]["color"] == "truecolour"
    assert result["ihdr"]["bit_depth"] == 8
    assert result["ihdr"]["interlaced"] is False


def test_chunk_walk_is_complete_and_clean(raw: bytes) -> None:
    result = png.parse(raw)
    types = [c["type"] for c in result["chunks"]]
    assert types[0] == "IHDR"
    assert types[-1] == "IEND"
    assert result["crc_failures"] == []
    assert all(c["crc_ok"] for c in result["chunks"])


def test_container_end_matches_file_and_detects_trailing_bytes(raw: bytes) -> None:
    result = png.parse(raw)
    assert result["container_end"] == len(raw)
    assert result["trailing_bytes"] == 0

    payload = b"PK\x03\x04secret"
    appended = png.parse(raw + payload)
    assert appended["trailing_bytes"] == len(payload)
    assert appended["container_end"] == len(raw)


def test_crc_mismatch_is_reported(raw: bytes) -> None:
    broken = bytearray(raw)
    # flip a byte inside the first IDAT payload
    start = broken.find(b"IDAT") + 4
    broken[start] ^= 0xFF
    result = png.parse(bytes(broken))
    assert result["crc_failures"] == ["IDAT"]


def test_truncated_file_raises(raw: bytes) -> None:
    with pytest.raises(errors.TruncatedStructure):
        png.parse(raw[:-20])


def test_wrong_signature_raises() -> None:
    with pytest.raises(errors.UnsupportedFormat):
        png.parse(b"\xff\xd8\xff\xe0 not a png")


def test_text_chunk_preview() -> None:
    # Pillow writes tEXt when given a pnginfo payload
    from PIL import PngImagePlugin

    info = PngImagePlugin.PngInfo()
    info.add_text("comment", "flag{chunk_text}")
    buf = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buf, format="PNG", pnginfo=info)
    result = png.parse(buf.getvalue())
    texts = [c for c in result["chunks"] if c["type"] == "tEXt"]
    assert texts and "flag{chunk_text}" in texts[0]["preview"]
