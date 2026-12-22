"""PNG structure parser: chunk walk with CRC and truncation handling."""
from __future__ import annotations

import struct
import zlib

from ..errors import TruncatedStructure, UnsupportedFormat

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

#: chunk types whose data is safe to keep as a short preview
_TEXT_CHUNKS = frozenset({"tEXt", "zTXt", "iTXt", "eXIf"})

_COLOR_TYPES = {
    0: "greyscale",
    2: "truecolour",
    3: "indexed",
    4: "greyscale+alpha",
    6: "truecolour+alpha",
}


def is_png(raw: bytes) -> bool:
    return raw.startswith(PNG_MAGIC)


def parse(raw: bytes) -> dict:
    """Walk every chunk, verifying CRCs and bounds.

    Raises ``UnsupportedFormat`` when the signature is wrong and
    ``TruncatedStructure`` when a chunk claims more bytes than exist or the
    stream ends before ``IEND``.
    """
    if not is_png(raw):
        raise UnsupportedFormat("missing PNG signature")

    chunks: list[dict] = []
    pos = len(PNG_MAGIC)
    ihdr: dict = {}
    while pos < len(raw):
        if pos + 8 > len(raw):
            raise TruncatedStructure(f"chunk header truncated at offset {pos}")
        length = struct.unpack(">I", raw[pos:pos + 4])[0]
        ctype = raw[pos + 4:pos + 8].decode("latin-1", "replace")
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(raw):
            raise TruncatedStructure(
                f"{ctype} chunk at offset {pos} claims {length} bytes, file ends early")
        data = raw[data_start:data_end]
        stored_crc = struct.unpack(">I", raw[data_end:crc_end])[0]
        entry = {
            "type": ctype,
            "offset": pos,
            "length": length,
            "crc_ok": zlib.crc32(raw[pos + 4:data_end]) & 0xFFFFFFFF == stored_crc,
            "critical": ctype.isupper(),
        }
        if ctype in _TEXT_CHUNKS:
            entry["preview"] = data[:200].decode("latin-1", "replace")
        if ctype == "IHDR" and length >= 13:
            width, height, depth, colour, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", data[:13])
            ihdr = {
                "width": width, "height": height, "bit_depth": depth,
                "color_type": colour,
                "color": _COLOR_TYPES.get(colour, f"unknown({colour})"),
                "interlaced": bool(interlace),
            }
        if ctype == "PLTE":
            entry["entries"] = length // 3
        chunks.append(entry)
        pos = crc_end
        if ctype == "IEND":
            break

    if not chunks or chunks[-1]["type"] != "IEND":
        raise TruncatedStructure("missing IEND chunk")

    return {
        "format": "PNG",
        "ihdr": ihdr,
        "chunks": chunks,
        "container_end": pos,
        "trailing_bytes": len(raw) - pos,
        "crc_failures": [c["type"] for c in chunks if not c["crc_ok"]],
    }
