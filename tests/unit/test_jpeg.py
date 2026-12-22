"""Tests for the JPEG segment parser."""
from __future__ import annotations

import io
import struct

import pytest
from PIL import Image

from stegoforge import errors
from stegoforge.formats import jpeg


def make_jpeg(size=(8, 6), colour=(1, 2, 3), **save_kwargs) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, format="JPEG", **save_kwargs)
    return buf.getvalue()


def segment(marker: int, payload: bytes = b"") -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload


SOF0_PAYLOAD = b"\x08\x00\x06\x00\x08\x01\x01\x11\x00"
SOS_PAYLOAD = b"\x01\x01\x00\x00\x3f\x00"
JFIF_PAYLOAD = b"JFIF\x00\x01\x02\x00\x00\x01\x00\x01\x00\x00"


def test_baseline_structure() -> None:
    result = jpeg.parse(make_jpeg())
    names = [s["name"] for s in result["segments"]]
    assert names[0] == "SOI"
    assert names[-1] == "EOI"
    assert result["frame"]["width"] == 8
    assert result["frame"]["height"] == 6
    assert result["frame"]["progressive"] is False
    assert result["scans"] == 1
    assert result["container_end"] == len(make_jpeg())
    assert result["trailing_bytes"] == 0


def test_jfif_details() -> None:
    result = jpeg.parse(make_jpeg())
    app0 = next(s for s in result["segments"] if s["name"] == "APP0")
    assert app0["jfif"]["version"] == "1.01"
    assert app0["jfif"]["thumbnail"] == {"width": 0, "height": 0}


def test_quant_and_huffman_tables_are_listed() -> None:
    result = jpeg.parse(make_jpeg())
    assert any(s["name"] == "DQT" and s.get("tables") for s in result["segments"])
    assert any(s["name"] == "DHT" and s.get("tables") for s in result["segments"])


def test_trailing_bytes_have_an_offset() -> None:
    raw = make_jpeg()
    payload = b"PK\x03\x04hidden"
    result = jpeg.parse(raw + payload)
    assert result["container_end"] == len(raw)
    assert result["trailing_bytes"] == len(payload)


def test_comment_payload_is_surfaced() -> None:
    result = jpeg.parse(make_jpeg(comment=b"flag{jpeg_comment}"))
    comments = [s["text"] for s in result["segments"] if s["name"] == "COM"]
    assert comments == ["flag{jpeg_comment}"]


def test_exif_marker_flagged() -> None:
    exif = Image.Exif()
    exif[0x010E] = "flag{in_exif}"
    result = jpeg.parse(make_jpeg(exif=exif.tobytes()))
    app1 = next(s for s in result["segments"] if s["name"] == "APP1")
    assert app1["exif"] is True
    assert app1["exif_byte_order"] in {"big", "little"}


def test_progressive_is_detected() -> None:
    result = jpeg.parse(make_jpeg(progressive=True))
    assert result["frame"]["progressive"] is True


def test_scan_data_with_stuffing_and_restart_markers() -> None:
    # FF 00 is a stuffed data byte, FF D0 is a restart marker: neither ends the scan.
    entropy = b"\x11\x22\xff\x00\x33\xff\xd0\x44\xff\xff\x00\x55"
    raw = (jpeg.SOI + segment(0xE0, JFIF_PAYLOAD)
           + segment(0xC0, SOF0_PAYLOAD) + segment(0xDA, SOS_PAYLOAD)
           + entropy + jpeg.EOI)
    result = jpeg.parse(raw)
    sos = next(s for s in result["segments"] if s["name"] == "SOS")
    assert sos["scan_bytes"] == len(entropy)
    assert result["scans"] == 1
    assert result["trailing_bytes"] == 0
    assert all(s["name"] != "RST0" for s in result["segments"])


def test_truncated_segment_raises() -> None:
    raw = jpeg.SOI + segment(0xE0, JFIF_PAYLOAD)[:-4]
    with pytest.raises(errors.TruncatedStructure):
        jpeg.parse(raw)


def test_missing_eoi_raises() -> None:
    with pytest.raises(errors.TruncatedStructure):
        jpeg.parse(make_jpeg()[:-2])


def test_truncated_scan_raises() -> None:
    raw = (jpeg.SOI + segment(0xC0, SOF0_PAYLOAD)
           + segment(0xDA, SOS_PAYLOAD) + b"\x12\x34")
    with pytest.raises(errors.TruncatedStructure):
        jpeg.parse(raw)


def test_wrong_signature_raises() -> None:
    with pytest.raises(errors.UnsupportedFormat):
        jpeg.parse(b"\x89PNG\r\n\x1a\n not a jpeg")
