"""Core analysis for StegoForge.

Everything here works on raw bytes so the same code path serves the
Streamlit dashboard, the CLI and the tests. No network calls, no uploads.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ExifTags

MAGIC = [
    (b"\x89PNG\r\n\x1a\n", "PNG"),
    (b"\xff\xd8\xff", "JPEG"),
    (b"GIF87a", "GIF"),
    (b"GIF89a", "GIF"),
    (b"BM", "BMP"),
    (b"II*\x00", "TIFF"),
    (b"MM\x00*", "TIFF"),
]

PRINTABLE = re.compile(rb"[\x20-\x7e]{6,}")


def sniff(raw: bytes) -> str:
    """Best-effort container format from magic bytes."""
    for magic, name in MAGIC:
        if raw.startswith(magic):
            return name
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "WEBP"
    return "unknown"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def entropy(data: bytes) -> float:
    """Shannon entropy in bits per byte (0.0 - 8.0)."""
    if not data:
        return 0.0
    counts = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256)
    probs = counts[counts > 0] / len(data)
    return float(-(probs * np.log2(probs)).sum())


def load_image(raw: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(raw))
    img.load()
    return img


# --------------------------------------------------------------------------
# metadata
# --------------------------------------------------------------------------

def image_info(img: Image.Image) -> dict:
    return {
        "format": img.format or "unknown",
        "mode": img.mode,
        "width": img.width,
        "height": img.height,
        "channels": len(img.getbands()),
        "bands": list(img.getbands()),
        "has_alpha": "A" in img.getbands() or img.mode == "P",
    }


def exif_tags(img: Image.Image) -> dict:
    try:
        raw_exif = img.getexif()
    except Exception:
        return {}
    out = {}
    for tag_id, value in raw_exif.items():
        name = ExifTags.TAGS.get(tag_id, f"tag_{tag_id}")
        text = str(value)
        if len(text) > 400:
            text = text[:400] + "..."
        out[name] = text
    # GPS sub-IFD, a classic hiding spot
    try:
        gps = raw_exif.get_ifd(0x8825)
        for tag_id, value in (gps or {}).items():
            name = ExifTags.GPSTAGS.get(tag_id, f"gps_{tag_id}")
            out[f"GPS:{name}"] = str(value)
    except Exception:
        pass
    return out


def png_chunks(raw: bytes) -> list[dict]:
    """Walk the PNG chunk list: type, declared length, offset, text preview."""
    chunks: list[dict] = []
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return chunks
    pos = 8
    while pos + 8 <= len(raw):
        length = int.from_bytes(raw[pos:pos + 4], "big")
        ctype = raw[pos + 4:pos + 8].decode("latin-1", "replace")
        data = raw[pos + 8:pos + 8 + length]
        entry = {"type": ctype, "length": length, "offset": pos}
        if ctype in ("tEXt", "iTXt", "zTXt", "eXIf"):
            entry["text"] = data[:400].decode("latin-1", "replace")
        chunks.append(entry)
        pos += 12 + length  # length + type + data + crc
        if ctype == "IEND":
            break
    return chunks


def container_end(raw: bytes, fmt: str) -> int | None:
    """Offset just past the logical end of the image container."""
    if fmt == "PNG":
        chunks = png_chunks(raw)
        if chunks:
            last = chunks[-1]
            return last["offset"] + 12 + last["length"]
        return None
    if fmt == "JPEG":
        idx = raw.rfind(b"\xff\xd9")
        return idx + 2 if idx != -1 else None
    if fmt == "GIF":
        idx = raw.rfind(b"\x3b")
        return idx + 1 if idx != -1 else None
    return None


def trailer(raw: bytes, fmt: str | None = None) -> bytes:
    """Bytes appended after the image's real end (a very common hiding spot)."""
    fmt = fmt or sniff(raw)
    end = container_end(raw, fmt)
    if end is None or end >= len(raw):
        return b""
    return raw[end:]


# --------------------------------------------------------------------------
# channels and bit planes
# --------------------------------------------------------------------------

def to_array(img: Image.Image) -> np.ndarray:
    """HxWxC uint8 array; palette images are expanded."""
    if img.mode in ("P", "LA"):
        img = img.convert("RGBA")
    elif img.mode not in ("RGB", "RGBA", "L"):
        img = img.convert("RGB")
    return np.array(img, dtype=np.uint8)


def channel_arrays(img: Image.Image) -> dict[str, np.ndarray]:
    arr = to_array(img)
    names = list(img.getbands()) if arr.ndim == 3 else ["L"]
    if arr.ndim == 2:
        return {"L": arr}
    if arr.shape[2] == 1:
        return {"L": arr[:, :, 0]}
    return {name: arr[:, :, i] for i, name in enumerate(names)}


def channel_image(plane: np.ndarray) -> Image.Image:
    """Render a single channel as a grayscale image for viewing."""
    return Image.fromarray(plane.astype(np.uint8), mode="L")


def bitplane_array(plane: np.ndarray, bit: int) -> np.ndarray:
    """Extract bit (0-7) as a 0/1 array."""
    if not 0 <= bit <= 7:
        raise ValueError(f"bit must be 0-7, got {bit}")
    return ((plane >> bit) & 1).astype(np.uint8)


def bitplane_image(plane: np.ndarray, bit: int) -> Image.Image:
    return Image.fromarray((bitplane_array(plane, bit) * 255).astype(np.uint8), mode="L")


def bitplane_stats(plane: np.ndarray) -> dict[int, float]:
    """Fraction of set bits per plane — ~0.5 means noise-like and unremarkable."""
    return {bit: float(bitplane_array(plane, bit).mean()) for bit in range(8)}


# --------------------------------------------------------------------------
# LSB extraction
# --------------------------------------------------------------------------

def lsb_bytes(img: Image.Image, channels=("R", "G", "B"), bit: int = 0, limit: int = 16384) -> bytes:
    """Read the LSB of the given channels in raster order, stopping at a NUL run."""
    planes = channel_arrays(img)
    picked = [planes[c] for c in channels if c in planes]
    if not picked:
        picked = list(planes.values())
    bits = [bitplane_array(p, bit).ravel() for p in picked]
    # interleave channels per pixel, which is how most tools embed
    stacked = np.stack(bits, axis=1).ravel()[: limit * 8]
    data = np.packbits(stacked, bitorder="big").tobytes()
    cut = data.find(b"\x00")
    return data if cut == -1 else data[:cut]


def lsb_text(img: Image.Image, channels=("R", "G", "B"), bit: int = 0,
             limit: int = 8192, min_len: int = 4) -> str | None:
    """Return the longest printable run found in the extracted LSB stream."""
    data = lsb_bytes(img, channels, bit, limit)
    runs = PRINTABLE.findall(data)
    if not runs:
        return None
    best = max(runs, key=len).decode("ascii", "replace")
    return best if len(best) >= min_len else None


# --------------------------------------------------------------------------
# strings
# --------------------------------------------------------------------------

def find_strings(raw: bytes, min_len: int = 6, limit: int = 60) -> list[dict]:
    """Printable ASCII runs, with offsets — the fastest way to spot a flag."""
    found = []
    for match in re.finditer(rb"[\x20-\x7e]{%d,}" % min_len, raw):
        found.append({
            "offset": match.start(),
            "text": match.group().decode("ascii", "replace")[:300],
            "length": match.end() - match.start(),
        })
        if len(found) >= limit:
            break
    return found


def interesting_strings(strings: list[dict]) -> list[dict]:
    """Filter to things that usually matter in a CTF: flags, paths, base64, commands."""
    patterns = re.compile(
        r"(flag|ctf|passw|secret|key|token|base64|powershell|cmd\.exe|/bin/|http|\
begin |ssh-|AKIA|-----BEGIN)", re.I)
    return [s for s in strings if patterns.search(s["text"])]


# --------------------------------------------------------------------------
# one-shot analysis used by the app, the CLI and the report
# --------------------------------------------------------------------------

@dataclass
class Analysis:
    name: str
    raw: bytes
    fmt: str
    image: Image.Image
    info: dict
    exif: dict
    chunks: list[dict]
    trailer: bytes
    strings: list[dict]
    sha: str
    notes: list[str] = field(default_factory=list)

    @property
    def size(self) -> int:
        return len(self.raw)

    @property
    def trailer_entropy(self) -> float:
        return entropy(self.trailer)


def analyze(raw: bytes, name: str = "image") -> Analysis:
    fmt = sniff(raw)
    img = load_image(raw)
    notes = []
    if fmt != (img.format or ""):
        notes.append(f"magic bytes say {fmt} but Pillow decoded {img.format}")
    if len(raw) == 0:
        raise ValueError("empty file")
    return Analysis(
        name=name,
        raw=raw,
        fmt=fmt,
        image=img,
        info=image_info(img),
        exif=exif_tags(img),
        chunks=png_chunks(raw),
        trailer=trailer(raw, fmt),
        strings=find_strings(raw),
        sha=sha256(raw),
        notes=notes,
    )
