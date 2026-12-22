"""Tests for the one-shot scan pipeline and its text rendering."""
from __future__ import annotations

import hashlib

import pytest

from stegoforge import errors, scan
from tests.fixtures import builders

CORPUS = builders.build_corpus()


def test_png_summary() -> None:
    result = scan.scan_bytes(CORPUS["clean.png"], "clean.png")
    assert result["format"] == "PNG"
    assert result["pixels"] == {"width": 64, "height": 48, "mode": "RGB"}
    assert result["trailing"] == {"offset": len(CORPUS["clean.png"]), "length": 0}
    assert len(result["structure"]["chunks"]) == 3
    assert result["sha256"] == hashlib.sha256(CORPUS["clean.png"]).hexdigest()


def test_text_chunk_flag_is_found() -> None:
    result = scan.scan_bytes(CORPUS["text_chunk.png"], "text_chunk.png")
    assert any(builders.FLAG_TEXT in hit["text"] for hit in result["strings"])


def test_lsb_payload_is_ranked_first() -> None:
    result = scan.scan_bytes(CORPUS["lsb_rgb.png"], "lsb_rgb.png")
    top = result["lsb"][0]
    assert builders.FLAG_LSB in top["preview"]
    assert "flag" in top["signatures"]


def test_appended_zip_offset_is_reported() -> None:
    result = scan.scan_bytes(CORPUS["appended_zip.png"], "appended_zip.png")
    assert result["trailing"]["offset"] == len(CORPUS["clean.png"])
    assert result["trailing"]["length"] > 0


def test_jpeg_comment_is_visible_to_the_string_scanner() -> None:
    result = scan.scan_bytes(CORPUS["com_payload.jpg"], "com_payload.jpg")
    assert any(builders.FLAG_COMMENT in hit["text"] for hit in result["strings"])


def test_clean_carrier_does_not_trigger_the_sweep() -> None:
    result = scan.scan_bytes(CORPUS["appended_zip.png"], "appended_zip.png")
    assert result["trailing"]["length"] > 0
    assert result["lsb"] == []


def test_extension_mismatch_is_warned() -> None:
    result = scan.scan_bytes(CORPUS["clean.png"], "challenge.jpg")
    assert result["extension_warning"] is not None
    assert "PNG" in result["extension_warning"]


def test_lsb_can_be_skipped() -> None:
    result = scan.scan_bytes(CORPUS["lsb_rgb.png"], include_lsb=False)
    assert result["lsb"] == []
    assert result["lsb_evaluated"] == 0


def test_unsupported_and_truncated_inputs_raise() -> None:
    with pytest.raises(errors.TruncatedStructure):
        scan.scan_bytes(CORPUS["truncated.png"])
    with pytest.raises(errors.UnsupportedFormat):
        scan.scan_bytes(b"not an image at all")


def test_render_text_covers_every_section() -> None:
    text = scan.render_text(scan.scan_bytes(CORPUS["lsb_rgb.png"], "lsb_rgb.png"))
    for expected in ("file", "sha256", "format", "pixels", "structure",
                     "trailing", "strings", "lsb", builders.FLAG_LSB):
        assert expected in text
