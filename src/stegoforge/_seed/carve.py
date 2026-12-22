"""Signature scanning: find file payloads hidden inside an image."""
from __future__ import annotations

SIGNATURES = [
    (b"PK\x03\x04", "ZIP archive", "zip"),
    (b"PK\x05\x06", "ZIP end-of-central-directory", "zip-eocd"),
    (b"%PDF-", "PDF document", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "PNG image", "png"),
    (b"\xff\xd8\xff\xe0", "JPEG (JFIF)", "jpg"),
    (b"\xff\xd8\xff\xe1", "JPEG (EXIF)", "jpg"),
    (b"Rar!\x1a\x07", "RAR archive", "rar"),
    (b"7z\xbc\xaf\x27\x1c", "7z archive", "7z"),
    (b"\x1f\x8b\x08", "gzip stream", "gz"),
    (b"BZh9", "bzip2 stream", "bz2"),
    (b"\xfd7zXZ\x00", "xz stream", "xz"),
    (b"\x7fELF", "ELF executable", "elf"),
    (b"MZ\x90\x00", "PE/Windows executable", "exe"),
    (b"\x00\x00\x01\xba", "MPEG program stream", "mpeg"),
    (b"ID3", "MP3 with ID3 header", "mp3"),
    (b"OggS", "OGG container", "ogg"),
    (b"RIFF", "RIFF container (WAV/AVI)", "riff"),
    (b"SQLite format 3\x00", "SQLite database", "sqlite"),
    (b"-----BEGIN", "PEM/private key block", "pem"),
]


def find_signatures(raw: bytes, min_offset: int = 8) -> list[dict]:
    """Locate embedded file signatures, skipping the one at offset 0 (the image itself)."""
    hits = []
    for magic, label, ext in SIGNATURES:
        start = 0
        while True:
            idx = raw.find(magic, start)
            if idx == -1:
                break
            if idx >= min_offset:
                hits.append({
                    "offset": idx,
                    "signature": magic.hex()[:16],
                    "label": label,
                    "ext": ext,
                    "bytes_after": len(raw) - idx,
                })
            start = idx + 1
    hits.sort(key=lambda h: h["offset"])
    # de-duplicate overlapping ZIP markers: keep the first PK\x03\x04 per region
    pruned = []
    for hit in hits:
        if pruned and hit["offset"] - pruned[-1]["offset"] < 8 and hit["ext"] == pruned[-1]["ext"]:
            continue
        pruned.append(hit)
    return pruned


def carve_payload(raw: bytes, offset: int) -> bytes:
    """Everything from the given offset to the end of the file — what binwalk -e would dump."""
    if not 0 <= offset < len(raw):
        raise ValueError(f"offset {offset} outside file of {len(raw)} bytes")
    return raw[offset:]


def zip_extent(raw: bytes, offset: int) -> int | None:
    """Size of a ZIP starting at offset, using the end-of-central-directory record."""
    eocd = raw.find(b"PK\x05\x06", offset)
    if eocd == -1:
        return None
    if eocd + 22 > len(raw):
        return None
    comment_len = int.from_bytes(raw[eocd + 20:eocd + 22], "little")
    return (eocd + 22 + comment_len) - offset
