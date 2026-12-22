"""Tests for the LSB sweep: extraction correctness and ranking behaviour."""
from __future__ import annotations

import numpy as np
from PIL import Image

from stegoforge.analysis import channels, lsb


def embed_flat(image: Image.Image, payload: bytes, bit: int = 0) -> Image.Image:
    """Interleaved RGB embedder: payload bits fill pixels, channel by channel."""
    arr = np.array(image.convert("RGB"))
    flat = arr.reshape(-1).copy()
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))
    mask = 0xFF ^ (1 << bit)
    flat[: bits.size] = (flat[: bits.size] & mask) | (bits << bit)
    return Image.fromarray(flat.reshape(arr.shape))


def embed_plane(image: Image.Image, channel_index: int, payload: bytes,
                bit: int = 0) -> Image.Image:
    """Planar embedder: payload bits fill one channel plane sequentially."""
    arr = np.array(image.convert("RGBA" if image.mode == "RGBA" else "RGB"))
    plane = arr[..., channel_index].reshape(-1).copy()
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))
    mask = 0xFF ^ (1 << bit)
    plane[: bits.size] = (plane[: bits.size] & mask) | (bits << bit)
    arr[..., channel_index] = plane.reshape(arr.shape[:2])
    return Image.fromarray(arr, "RGBA" if image.mode == "RGBA" else "RGB")


def grey(size=(48, 48), value=90) -> Image.Image:
    return Image.new("RGB", size, (value, value, value))


def test_interleaved_rgb_bit0_is_ranked_first() -> None:
    payload = b"flag{lsb_bit0}"
    image = embed_flat(grey(), payload)
    result = lsb.sweep(channels.split(image))
    top = result["candidates"][0]
    assert top["config"] == {
        "channels": ["R", "G", "B"], "bit": 0,
        "layout": "interleaved", "bit_order": "msb",
    }
    assert "flag" in top["signatures"]
    assert payload.decode() in top["preview"]


def test_extract_round_trips_the_embedded_bytes() -> None:
    payload = b"flag{roundtrip}"
    image = embed_flat(grey(), payload)
    config = lsb.Config(("R", "G", "B"), bit=0, layout="interleaved", bit_order="msb")
    data = lsb.extract(channels.split(image), config)
    assert data[: len(payload)] == payload


def test_planar_single_channel_payload_is_found() -> None:
    payload = b"flag{planar_red}"
    image = embed_plane(grey((64, 64), 200), 0, payload)
    result = lsb.sweep(channels.split(image))
    labels = [candidate["label"] for candidate in result["candidates"]]
    assert "R bit0 planar msb" in labels


def test_alpha_plane_bit1_is_found() -> None:
    payload = b"flag{alpha_bit1}"
    image = Image.new("RGBA", (64, 64), (10, 20, 30, 200))
    image = embed_plane(image, 3, payload, bit=1)
    result = lsb.sweep(channels.split(image))
    labels = [candidate["label"] for candidate in result["candidates"]]
    assert "A bit1 planar msb" in labels


def test_region_restricts_extraction() -> None:
    image = embed_flat(grey((32, 32)), b"flag{region}")
    planes = channels.split(image)
    region = lsb.Region(0, 0, 8, 8)
    data = lsb.extract(planes, lsb.Config(("R", "G", "B")), region)
    assert len(data) == (8 * 8 * 3) // 8
    whole = lsb.extract(planes, lsb.Config(("R", "G", "B")))
    assert len(whole) == (32 * 32 * 3) // 8


def test_embedded_signature_is_reported() -> None:
    payload = b"PK\x03\x04" + b"\x00" * 40
    image = embed_flat(grey(), payload)
    result = lsb.sweep(channels.split(image))
    top = result["candidates"][0]
    assert "ZIP" in top["signatures"]
    assert top["printable_ratio"] < 0.5


def test_sweep_is_deterministic() -> None:
    image = embed_flat(grey(), b"flag{deterministic}")
    first = lsb.sweep(channels.split(image))
    second = lsb.sweep(channels.split(image))
    assert [c["label"] for c in first["candidates"]] == [
        c["label"] for c in second["candidates"]]


def test_noise_image_has_no_high_scoring_candidates() -> None:
    rng = np.random.default_rng(1234)
    image = Image.fromarray(rng.integers(0, 256, (64, 64, 3), dtype=np.uint8))
    result = lsb.sweep(channels.split(image))
    assert result["candidates"] == []
    assert result["evaluated"] > 0


def test_flat_bit_plane_is_not_reported_as_text() -> None:
    # 0x55 repeated is printable but is just an alternating bit plane.
    image = Image.fromarray(np.full((64, 64, 3), 0x55, dtype=np.uint8))
    result = lsb.sweep(channels.split(image))
    assert result["candidates"] == []


def test_default_threshold_rejects_junk_but_keeps_flags() -> None:
    assert lsb.score_bytes(b"U" * 1024)["score"] < 1.5
    assert lsb.score_bytes(bytes(range(256)) * 4)["score"] < 1.5
    assert lsb.score_bytes(b"flag{threshold}" + b"\x00" * 64)["score"] > 1.5


def test_config_validation() -> None:
    import pytest

    with pytest.raises(ValueError):
        lsb.Config(())
    with pytest.raises(ValueError):
        lsb.Config(("R",), bit=8)
    with pytest.raises(ValueError):
        lsb.Config(("R",), layout="diagonal")
    with pytest.raises(ValueError):
        lsb.Config(("R",), bit_order="middle")
