"""LSB sweep (N3/N4): extract bit-plane candidates and rank them.

The sweep is a closed matrix rather than an infinite search: channel subsets
(single channels, RGB, RGBA, BGR), bits 0-2, interleaved or planar packing, and
both bit orders. For each configuration the extracted bytes are scored by
printable ratio, embedded signatures and a ``stegano``-style length prefix, so
the true embedding usually lands in the top three instead of requiring the user
to try configurations by hand.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .region import Region

#: (prefix, name) — the same table the carve phase will use, kept small here.
SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "PNG"),
    (b"PK\x03\x04", "ZIP"),
    (b"PK\x05\x06", "ZIP"),
    (b"%PDF", "PDF"),
    (b"\xff\xd8\xff", "JPEG"),
    (b"GIF87a", "GIF"),
    (b"GIF89a", "GIF"),
    (b"BZh", "BZIP2"),
    (b"\x1f\x8b", "GZIP"),
    (b"7z\xbc\xaf\x27\x1c", "ZIP"),
    (b"Rar!\x1a\x07", "RAR"),
    (b"flag{", "flag"),
    (b"CTF{", "flag"),
    (b"http://", "URL"),
    (b"https://", "URL"),
)

_LAYOUTS = ("interleaved", "planar")
_BIT_ORDERS = ("msb", "lsb")
_SAMPLE_BYTES = 64 * 1024


@dataclass(frozen=True)
class Config:
    """One point in the sweep matrix."""

    channels: tuple[str, ...]
    bit: int = 0
    layout: str = "interleaved"
    bit_order: str = "msb"

    def __post_init__(self) -> None:
        if not self.channels:
            raise ValueError("at least one channel is required")
        if not 0 <= self.bit <= 7:
            raise ValueError(f"bit must be 0-7, got {self.bit}")
        if self.layout not in _LAYOUTS:
            raise ValueError(f"layout must be one of {_LAYOUTS}")
        if self.bit_order not in _BIT_ORDERS:
            raise ValueError(f"bit order must be one of {_BIT_ORDERS}")

    def label(self) -> str:
        return (f"{'+'.join(self.channels)} bit{self.bit} "
                f"{self.layout} {self.bit_order}")

    def as_dict(self) -> dict:
        return {
            "channels": list(self.channels),
            "bit": self.bit,
            "layout": self.layout,
            "bit_order": self.bit_order,
        }


def _selected_bits(planes: dict[str, np.ndarray], config: Config,
                   region: Region | None) -> np.ndarray:
    arrays = []
    for name in config.channels:
        arr = np.asarray(planes[name])
        if region is not None:
            arr = region.crop(arr)
        arrays.append(arr)
    if config.layout == "interleaved":
        stacked = np.stack(arrays, axis=-1)
        return (((stacked >> config.bit) & 1).astype(np.uint8)).reshape(-1)
    values = [(((arr >> config.bit) & 1).astype(np.uint8)).reshape(-1)
              for arr in arrays]
    return np.concatenate(values)


def extract(planes: dict[str, np.ndarray], config: Config,
            region: Region | None = None) -> bytes:
    """Extract the bytes described by one configuration."""
    values = _selected_bits(planes, config, region)
    bitorder = "big" if config.bit_order == "msb" else "little"
    return np.packbits(values, bitorder=bitorder).tobytes()


def score_bytes(data: bytes, sample: int = 4096) -> dict:
    """Heuristic score in the 0-8 range; below 1 means 'looks like noise'.

    Two guards against the classic false positives: a stream of one or two
    repeated byte values (a flat bit plane reads as ``UUUU...``, which is
    printable) is scored down rather than reported, and random noise lands
    around 0.74, below the default threshold.
    """
    head = data[:sample]
    if not head:
        return {"score": 0.0, "printable_ratio": 0.0, "signatures": []}

    printable = sum(1 for byte in head
                    if 0x20 <= byte <= 0x7E or byte in (0x09, 0x0A, 0x0D))
    ratio = printable / len(head)
    score = ratio * 2.0

    hits = [name for prefix, name in SIGNATURES if data.startswith(prefix)]
    if hits:
        score += 3.0
    lowered = head.lower()
    if b"flag{" in lowered or b"ctf{" in lowered:
        score += 2.0
    if len(data) >= 4 and int.from_bytes(data[:4], "big") == len(data) - 4:
        score += 2.5  # length-prefixed payload, the stegano convention
    if ratio > 0.95 and len(head) > 16:
        score += 0.5
    if len(head) >= 64 and len(set(head)) <= 2:
        score *= 0.1

    return {"score": round(score, 3), "printable_ratio": round(ratio, 3),
            "signatures": hits}


def candidate_configs(planes: dict[str, np.ndarray], max_bit: int = 2) -> list[Config]:
    """The sweep matrix for the channel names actually present."""
    names = list(planes)
    subsets: list[tuple[str, ...]] = [(name,) for name in names]

    rgb = tuple(name for name in ("R", "G", "B") if name in planes)
    if len(rgb) == 3:
        subsets.append(rgb)
        subsets.append(tuple(reversed(rgb)))
    rgba = tuple(name for name in ("R", "G", "B", "A") if name in planes)
    if len(rgba) == 4:
        subsets.append(rgba)

    configs = []
    for subset in dict.fromkeys(subsets):
        for bit in range(max_bit + 1):
            for layout in _LAYOUTS:
                for bit_order in _BIT_ORDERS:
                    configs.append(Config(subset, bit, layout, bit_order))
    return configs


def sweep(planes: dict[str, np.ndarray], region: Region | None = None,
          max_bit: int = 2, limit: int = 10, min_score: float = 1.5) -> dict:
    """Extract every configuration, score it, and return the ranked leaders."""
    configs = candidate_configs(planes, max_bit=max_bit)
    candidates = []
    for config in configs:
        data = extract(planes, config, region)
        scored = score_bytes(data)
        if scored["score"] < min_score:
            continue
        candidates.append({
            "label": config.label(),
            "config": config.as_dict(),
            "score": scored["score"],
            "printable_ratio": scored["printable_ratio"],
            "signatures": scored["signatures"],
            "size": len(data),
            "preview": _preview(data),
            "hex": data[:32].hex(),
            "sample": data[:_SAMPLE_BYTES],
        })

    candidates.sort(key=lambda item: (-item["score"], item["label"]))
    return {
        "candidates": candidates[:limit],
        "evaluated": len(configs),
        "above_threshold": len(candidates),
        "truncated": len(candidates) > limit,
        "max_bit": max_bit,
        "region": region.as_dict() if region is not None else None,
    }


def _preview(data: bytes, length: int = 120) -> str:
    text = data[:length].decode("latin-1", "replace")
    return "".join(ch if " " <= ch <= "~" else "." for ch in text)
