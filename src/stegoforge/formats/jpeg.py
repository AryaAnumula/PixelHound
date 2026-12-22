"""JPEG structure parser: marker walk that understands entropy-coded scan data.

The thing a naive marker walker gets wrong is treating bytes inside the
entropy-coded data as markers. Everything after ``SOS`` is skipped with the JPEG
stuffing rules (``FF 00`` is data, ``FF D0-D7`` are restart markers, runs of
``FF`` are fill bytes) until a real marker appears.
"""
from __future__ import annotations

import struct

from ..errors import TruncatedStructure, UnsupportedFormat

SOI = b"\xff\xd8"
EOI = b"\xff\xd9"

_SOF = {
    0xC0: "SOF0", 0xC1: "SOF1", 0xC2: "SOF2", 0xC3: "SOF3",
    0xC5: "SOF5", 0xC6: "SOF6", 0xC7: "SOF7",
    0xC9: "SOF9", 0xCA: "SOF10", 0xCB: "SOF11",
    0xCD: "SOF13", 0xCE: "SOF14", 0xCF: "SOF15",
}

_PROGRESSIVE = frozenset({0xC2, 0xC6, 0xCA, 0xCE})
_ARITHMETIC = frozenset({0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})

_NAMES = {
    0x01: "TEM", 0xC4: "DHT", 0xCC: "DAC", 0xD8: "SOI", 0xD9: "EOI",
    0xDA: "SOS", 0xDB: "DQT", 0xDC: "DNL", 0xDD: "DRI", 0xDE: "DHP",
    0xDF: "EXP", 0xFE: "COM",
}

#: markers that carry no length field
_STANDALONE = frozenset({0x01, 0xD8, 0xD9}) | frozenset(range(0xD0, 0xD8))


def is_jpeg(raw: bytes) -> bool:
    return raw.startswith(SOI)


def marker_name(marker: int) -> str:
    if marker in _SOF:
        return _SOF[marker]
    if 0xE0 <= marker <= 0xEF:
        return f"APP{marker - 0xE0}"
    return _NAMES.get(marker, f"0xFF{marker:02X}")


def parse(raw: bytes) -> dict:
    """Walk every segment, following JPEG stuffing rules inside scan data."""
    if not is_jpeg(raw):
        raise UnsupportedFormat("missing JPEG SOI marker")

    segments: list[dict] = [
        {"marker": 0xD8, "name": "SOI", "offset": 0, "length": 2},
    ]
    frame: dict = {}
    scans = 0
    pos = 2
    container_end: int | None = None

    while pos < len(raw):
        start = pos
        if raw[pos] != 0xFF:
            raise TruncatedStructure(
                f"expected marker at offset {pos}, found 0x{raw[pos]:02X}")
        while pos < len(raw) and raw[pos] == 0xFF:
            pos += 1
        if pos >= len(raw):
            raise TruncatedStructure(f"marker at offset {start} is truncated")
        marker = raw[pos]
        pos += 1

        if marker == 0x00:
            raise TruncatedStructure(
                f"stuffed byte outside scan data at offset {start}")
        name = marker_name(marker)

        if marker == 0xD9:
            segments.append(
                {"marker": marker, "name": name, "offset": start, "length": 2})
            container_end = pos
            break

        if marker in _STANDALONE:
            segments.append({"marker": marker, "name": name,
                             "offset": start, "length": pos - start})
            continue

        if pos + 2 > len(raw):
            raise TruncatedStructure(f"{name} at offset {start} has no length field")
        length = struct.unpack(">H", raw[pos:pos + 2])[0]
        if length < 2:
            raise TruncatedStructure(
                f"{name} at offset {start} declares invalid length {length}")
        data_start = pos + 2
        data_end = pos + length
        if data_end > len(raw):
            raise TruncatedStructure(
                f"{name} at offset {start} claims {length} bytes, file ends early")
        data = raw[data_start:data_end]

        entry: dict = {"marker": marker, "name": name, "offset": start,
                       "length": length, "data_offset": data_start}
        _describe(entry, marker, data)

        if marker in _SOF:
            frame = _frame(data)
            frame["progressive"] = marker in _PROGRESSIVE
            frame["arithmetic"] = marker in _ARITHMETIC
            entry["size"] = f"{frame.get('width')}x{frame.get('height')}"

        if marker == 0xDA:
            scans += 1
            next_marker = _scan_end(raw, data_end, start)
            entry["scan_bytes"] = next_marker - data_end
            segments.append(entry)
            pos = next_marker
            continue

        segments.append(entry)
        pos = data_end

    if container_end is None:
        raise TruncatedStructure("missing JPEG EOI marker")

    return {
        "format": "JPEG",
        "segments": segments,
        "frame": frame,
        "scans": scans,
        "container_end": container_end,
        "trailing_bytes": len(raw) - container_end,
    }


def _scan_end(raw: bytes, pos: int, sos_offset: int) -> int:
    """Offset of the first real marker after entropy-coded data."""
    i = pos
    n = len(raw)
    while i < n - 1:
        if raw[i] != 0xFF:
            i += 1
            continue
        j = i + 1
        while j < n and raw[j] == 0xFF:
            j += 1
        if j >= n:
            break
        nxt = raw[j]
        if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
            i = j + 1
            continue
        return i
    raise TruncatedStructure(
        f"entropy-coded data after SOS at offset {sos_offset} never terminates")


def _describe(entry: dict, marker: int, data: bytes) -> None:
    if marker == 0xE0 and data.startswith(b"JFIF\x00") and len(data) >= 14:
        major, minor, units, xd, yd, tw, th = struct.unpack(">BBBHHBB", data[5:14])
        entry["jfif"] = {
            "version": f"{major}.{minor:02d}",
            "units": {0: "none", 1: "inch", 2: "cm"}.get(units, str(units)),
            "x_density": xd,
            "y_density": yd,
            "thumbnail": {"width": tw, "height": th},
        }
    elif marker == 0xE1:
        if data.startswith(b"Exif\x00\x00"):
            entry["exif"] = True
            entry["exif_byte_order"] = "big" if data[6:8] == b"MM" else "little"
        elif data.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
            entry["xmp"] = True
    elif marker == 0xE2 and data.startswith(b"ICC_PROFILE\x00") and len(data) >= 14:
        entry["icc"] = {"sequence": data[12], "count": data[13]}
    elif marker == 0xED and data.startswith(b"Photoshop 3.0\x00"):
        entry["iptc"] = True
    elif marker == 0xEE and data.startswith(b"Adobe"):
        entry["adobe"] = True
    elif marker == 0xFE:
        entry["text"] = data[:200].decode("latin-1", "replace")
        entry["hex"] = data[:48].hex()
    elif marker == 0xDB:
        entry["tables"] = _quant_tables(data)
    elif marker == 0xC4:
        entry["tables"] = _huffman_tables(data)
    elif marker == 0xDD and len(data) >= 2:
        entry["restart_interval"] = struct.unpack(">H", data[:2])[0]
    elif marker == 0xDA and len(data) >= 4:
        count = data[0]
        entry["components"] = count
        tail = 1 + 3 * count
        if len(data) >= tail + 3:
            ss, se, ahal = data[tail], data[tail + 1], data[tail + 2]
            entry["spectral"] = f"{ss}-{se}"
            entry["successive"] = f"{ahal >> 4}/{ahal & 0x0F}"


def _frame(data: bytes) -> dict:
    if len(data) < 6:
        return {}
    precision = data[0]
    height, width = struct.unpack(">HH", data[1:5])
    count = data[5]
    components = []
    off = 6
    for _ in range(count):
        if off + 3 > len(data):
            break
        cid, sampling, table = data[off], data[off + 1], data[off + 2]
        off += 3
        components.append({
            "id": cid,
            "h": sampling >> 4,
            "v": sampling & 0x0F,
            "quant_table": table,
        })
    return {
        "precision": precision,
        "width": width,
        "height": height,
        "components": components,
    }


def _quant_tables(data: bytes) -> list[dict]:
    tables = []
    off = 0
    while off < len(data):
        pq_tq = data[off]
        off += 1
        precision = 16 if pq_tq >> 4 else 8
        table_id = pq_tq & 0x0F
        size = 64 * (2 if precision == 16 else 1)
        if off + size > len(data):
            break
        off += size
        tables.append({"id": table_id, "precision": precision})
    return tables


def _huffman_tables(data: bytes) -> list[dict]:
    tables = []
    off = 0
    while off + 17 <= len(data):
        tcth = data[off]
        counts = data[off + 1:off + 17]
        off += 17 + sum(counts)
        tables.append({
            "class": "DC" if tcth >> 4 == 0 else "AC",
            "id": tcth & 0x0F,
        })
    return tables
