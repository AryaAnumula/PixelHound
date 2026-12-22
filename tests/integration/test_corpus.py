"""Every generated fixture must parse as the format its bytes claim.

This is the P1 exit criterion in test form: structure parsing works across PNG
colour types, both JPEG paths, appended data and a truncated file.
"""
from __future__ import annotations

import pytest

from stegoforge import errors, sniff
from stegoforge.formats import jpeg, png
from tests.fixtures import builders

CORPUS = builders.build_corpus()


def test_corpus_is_complete() -> None:
    assert len(CORPUS) == 10


@pytest.mark.parametrize("name", sorted(CORPUS))
def test_sniff_matches_extension(name: str) -> None:
    expected = "JPEG" if name.endswith(".jpg") else "PNG"
    assert sniff.sniff(CORPUS[name]) == expected


def test_clean_png_and_jpeg_parse() -> None:
    parsed_png = png.parse(CORPUS["clean.png"])
    assert parsed_png["ihdr"]["width"] == builders.IMAGE_SIZE[0]
    assert parsed_png["trailing_bytes"] == 0
    assert parsed_png["crc_failures"] == []

    parsed_jpg = jpeg.parse(CORPUS["clean.jpg"])
    assert parsed_jpg["frame"]["width"] == builders.IMAGE_SIZE[0]
    assert parsed_jpg["scans"] >= 1
    assert parsed_jpg["trailing_bytes"] == 0


def test_palette_and_onebit_variants_parse() -> None:
    assert png.parse(CORPUS["palette.png"])["ihdr"]["color"] == "indexed"
    assert png.parse(CORPUS["onebit.png"])["ihdr"]["bit_depth"] == 1


def test_appended_zip_offset_is_exact() -> None:
    parsed = png.parse(CORPUS["appended_zip.png"])
    assert parsed["container_end"] == len(CORPUS["clean.png"])
    assert parsed["trailing_bytes"] > 0


def test_trailing_jpeg_offset_is_exact() -> None:
    parsed = jpeg.parse(CORPUS["trailing.jpg"])
    assert parsed["container_end"] == len(CORPUS["clean.jpg"])
    assert parsed["trailing_bytes"] > 0


def test_text_chunk_payload_is_visible() -> None:
    parsed = png.parse(CORPUS["text_chunk.png"])
    previews = [chunk.get("preview", "") for chunk in parsed["chunks"]
                if chunk["type"] == "tEXt"]
    assert any(builders.FLAG_TEXT in preview for preview in previews)


def test_jpeg_comment_payload_is_visible() -> None:
    parsed = jpeg.parse(CORPUS["com_payload.jpg"])
    comments = [segment.get("text", "") for segment in parsed["segments"]
                if segment["name"] == "COM"]
    assert any(builders.FLAG_COMMENT in text for text in comments)


def test_truncated_png_raises() -> None:
    with pytest.raises(errors.TruncatedStructure):
        png.parse(CORPUS["truncated.png"])
