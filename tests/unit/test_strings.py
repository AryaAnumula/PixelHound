"""Tests for hidden-string discovery."""
from __future__ import annotations

from stegoforge.analysis import strings


def embed_shifted(payload: bytes, bits: int) -> bytes:
    """Inverse of ``shift_stream``: place payload bits at offset ``bits``."""
    mask = (1 << bits) - 1
    raw = bytearray(len(payload) + 1)
    for i, byte in enumerate(payload):
        previous = payload[i - 1] if i else 0
        raw[i] = (((previous & mask) << (8 - bits)) | (byte >> bits)) & 0xFF
    # carry byte: the low bits of the final payload byte live in raw[len(payload)]
    raw[len(payload)] = ((payload[-1] & mask) << (8 - bits)) & 0xFF
    return bytes(raw)


def test_plain_ascii_offset() -> None:
    raw = b"\x00\x00flag{plain_text}\x00\x00"
    result = strings.scan(raw, min_length=5)
    hit = next(r for r in result["results"] if r["text"] == "flag{plain_text}")
    assert hit["bit_shift"] == 0
    assert hit["offset"] == 2
    assert "flag" in hit["tags"]


def test_bit_shifted_payload_is_realigned() -> None:
    payload = b"flag{shifted_bits}"
    for bits in range(1, 8):
        raw = embed_shifted(payload, bits)
        assert strings.shift_stream(raw, bits)[: len(payload)] == payload
        result = strings.scan(raw, min_length=5)
        assert any(r["text"] == payload.decode() and r["bit_shift"] == bits
                   for r in result["results"]), bits


def test_utf16_both_endians() -> None:
    payload = "flag{utf16_text}"
    for encoding in ("utf-16-le", "utf-16-be"):
        result = strings.scan(payload.encode(encoding), min_length=5)
        assert any(r["text"] == payload and r["encoding"] == encoding
                   for r in result["results"]), encoding


def test_flag_outranks_generic_text() -> None:
    raw = b"AAAAAAAAAAAAAAAA\x00flag{ranked_first}\x00BBBBBBBBBBBBBBBB"
    result = strings.scan(raw, min_length=5)
    assert result["results"][0]["text"] == "flag{ranked_first}"


def test_base64_blob_is_tagged() -> None:
    raw = b"aGVsbG8gd29ybGQgdGhpcyBpcyBiYXNlNjQ="
    result = strings.scan(raw, min_length=5)
    hit = next(r for r in result["results"] if r["text"].startswith("aGVsbG8"))
    assert "base64" in hit["tags"]


def test_min_length_filters_short_runs() -> None:
    result = strings.scan(b"abcd\x00efgh", min_length=8)
    assert result["results"] == []


def test_limit_reports_truncation() -> None:
    raw = b"".join(f"flag{{number_{i:02d}}}".encode() + b"\x00" for i in range(5))
    result = strings.scan(raw, min_length=5, limit=2)
    assert result["found"] == 5
    assert len(result["results"]) == 2
    assert result["truncated"] is True


def test_oversized_input_is_capped() -> None:
    result = strings.scan(b"flag{capped}" * 100, min_length=5, max_bytes=16)
    assert result["truncated"] is True
