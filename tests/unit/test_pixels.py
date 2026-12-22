"""Tests for the pixel-domain building blocks."""
from __future__ import annotations

import io
import struct
import zlib

import numpy as np
import pytest
from PIL import Image

from stegoforge import errors
from stegoforge.analysis import bitplanes, channels
from stegoforge.analysis.region import Region
from stegoforge.formats import png


def test_region_parse_accepts_punctuation() -> None:
    assert Region.parse("10,20,30,40") == Region(10, 20, 30, 40)
    assert Region.parse("10 20 30 40") == Region(10, 20, 30, 40)
    assert Region.parse("10x20x30x40") == Region(10, 20, 30, 40)


@pytest.mark.parametrize("spec", ["10,20", "a,b,c,d", "-1,0,5,5", "0,0,0,5"])
def test_region_rejects_bad_specs(spec: str) -> None:
    with pytest.raises(errors.InvalidRegion):
        Region.parse(spec)


def test_region_crop_and_bounds() -> None:
    arr = np.arange(16, dtype=np.uint8).reshape(4, 4)
    cropped = Region(1, 1, 2, 2).crop(arr)
    assert cropped.tolist() == [[5, 6], [9, 10]]
    with pytest.raises(errors.InvalidRegion):
        Region(3, 3, 2, 2).crop(arr)


def test_region_clamp_trims_overhang() -> None:
    assert Region(2, 2, 10, 10).clamp((4, 4)) == Region(2, 2, 2, 2)
    assert Region(0, 0, 4, 4).clamp((4, 4)) == Region(0, 0, 4, 4)


def test_split_rgb_and_arithmetic() -> None:
    image = Image.new("RGB", (2, 2), (200, 50, 10))
    planes = channels.split(image)
    assert list(planes) == ["R", "G", "B"]
    assert int(planes["R"][0, 0]) == 200
    views = channels.arithmetic(planes)
    assert int(views["R-G"][0, 0]) == 150
    assert int(views["R+G-B"][0, 0]) == 240
    assert int(views["R^G"][0, 0]) == 200 ^ 50


def test_arithmetic_clips_instead_of_wrapping() -> None:
    image = Image.new("RGB", (1, 1), (10, 40, 200))
    views = channels.arithmetic(channels.split(image))
    assert int(views["R-G"][0, 0]) == 0
    assert int(views["R+G-B"][0, 0]) == 0


def test_split_rgba_palette_and_greyscale() -> None:
    rgba = Image.new("RGBA", (2, 2), (1, 2, 3, 4))
    assert list(channels.split(rgba)) == ["R", "G", "B", "A"]

    palette = Image.new("P", (2, 2))
    palette.putpalette([i for i in range(256) for _ in range(3)])
    palette.putdata([0, 1, 2, 3])
    indexed = channels.split(palette)
    assert list(indexed) == ["P"]
    assert indexed["P"].shape == (2, 2)

    grey = Image.new("L", (2, 2), 128)
    assert list(channels.split(grey)) == ["L"]


def test_arithmetic_empty_without_rgb() -> None:
    assert channels.arithmetic({"L": np.zeros((2, 2), dtype=np.uint8)}) == {}


def _png_with_bad_idat() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (5, 6, 7)).save(buf, format="PNG")
    raw = bytearray(buf.getvalue())
    idat = raw.find(b"IDAT")
    length = struct.unpack(">I", raw[idat - 4:idat])[0]
    start = idat + 4
    raw[start:start + length] = b"\x00" * length  # invalid zlib stream
    crc = zlib.crc32(bytes(raw[idat:start + length])) & 0xFFFFFFFF
    raw[start + length:start + length + 4] = struct.pack(">I", crc)
    return bytes(raw)


def test_corrupt_pixel_data_raises_decode_failure() -> None:
    raw = _png_with_bad_idat()
    png.parse(raw)  # container structure is still valid
    with pytest.raises(errors.DecodeFailure):
        channels.load(raw)


def test_to_png_is_a_png() -> None:
    data = channels.to_png(np.zeros((4, 4), dtype=np.uint8))
    assert data.startswith(b"\x89PNG\r\n\x1a\n")


def test_planes_extract_each_bit() -> None:
    arr = np.array([[0, 1], [2, 3]], dtype=np.uint8)
    extracted = bitplanes.planes(arr)
    assert extracted[0].tolist() == [[0, 255], [0, 255]]
    assert extracted[1].tolist() == [[0, 0], [255, 255]]
    assert extracted[7].tolist() == [[0, 0], [0, 0]]


def test_combine_round_trips() -> None:
    arr = np.array([[0, 1, 2], [3, 254, 255]], dtype=np.uint8)
    assert np.array_equal(bitplanes.combine(bitplanes.planes(arr)), arr)


def test_stats_fraction() -> None:
    arr = np.array([[0, 1], [2, 3]], dtype=np.uint8)
    stats = bitplanes.stats(arr)
    assert stats[0]["set_fraction"] == pytest.approx(0.5)
    assert stats[1]["set_fraction"] == pytest.approx(0.5)
    assert stats[7]["set_fraction"] == 0.0
