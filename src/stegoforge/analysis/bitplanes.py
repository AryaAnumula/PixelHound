"""Bit-plane inspection (K4): eight planes per channel plus set-bit statistics."""
from __future__ import annotations

import numpy as np

PLANE_COUNT = 8


def planes(channel: np.ndarray) -> list[np.ndarray]:
    """Eight planes, index 0 = least significant bit, values 0 or 255."""
    arr = np.asarray(channel)
    return [(((arr >> bit) & 1) * 255).astype(np.uint8) for bit in range(PLANE_COUNT)]


def stats(channel: np.ndarray) -> list[dict]:
    """Set-bit fraction per plane — a flat 50% is what random data looks like."""
    arr = np.asarray(channel)
    total = arr.size or 1
    return [
        {"bit": bit, "set_fraction": float(((arr >> bit) & 1).sum()) / total}
        for bit in range(PLANE_COUNT)
    ]


def combine(plane_images: list[np.ndarray]) -> np.ndarray:
    """Inverse of :func:`planes`; useful for tests and for re-saving a plane set."""
    if len(plane_images) != PLANE_COUNT:
        raise ValueError(f"expected {PLANE_COUNT} planes, got {len(plane_images)}")
    out = np.zeros(np.asarray(plane_images[0]).shape, dtype=np.uint8)
    for bit, plane in enumerate(plane_images):
        out |= ((np.asarray(plane) // 255).astype(np.uint8) & 1) << bit
    return out
