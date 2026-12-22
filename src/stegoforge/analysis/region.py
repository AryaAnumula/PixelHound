"""Rectangle selection shared by every pixel-domain check (N15).

Keeping this in one place is what makes ``--region x,y,w,h`` and the UI crop
behave identically: both build a ``Region`` and hand it to the same functions.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..errors import InvalidRegion


@dataclass(frozen=True)
class Region:
    """A half-open rectangle ``[x, x + width) x [y, y + height)``."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.x < 0 or self.y < 0:
            raise InvalidRegion(f"region origin must be non-negative: {self}")
        if self.width <= 0 or self.height <= 0:
            raise InvalidRegion(f"region size must be positive: {self}")

    @classmethod
    def parse(cls, spec: str) -> Region:
        """Parse ``"x,y,w,h"`` (commas, spaces or an ``x`` separator)."""
        cleaned = spec.replace("x", ",").replace(" ", ",")
        parts = [part for part in cleaned.split(",") if part]
        if len(parts) != 4:
            raise InvalidRegion(f"expected x,y,w,h — got {spec!r}")
        try:
            x, y, width, height = (int(part) for part in parts)
        except ValueError as exc:
            raise InvalidRegion(f"region values must be integers: {spec!r}") from exc
        return cls(x, y, width, height)

    def crop(self, array: np.ndarray) -> np.ndarray:
        """Return the pixels inside the rectangle, or raise if it does not fit."""
        rows, cols = array.shape[:2]
        if self.x + self.width > cols or self.y + self.height > rows:
            raise InvalidRegion(
                f"region {self.as_str()} does not fit inside {cols}x{rows}")
        return array[self.y:self.y + self.height, self.x:self.x + self.width]

    def clamp(self, shape: tuple[int, int]) -> Region:
        """Fit the rectangle inside ``(rows, cols)``, trimming the overhang."""
        rows, cols = shape[:2]
        x = min(self.x, max(cols - 1, 0))
        y = min(self.y, max(rows - 1, 0))
        width = min(self.width, cols - x)
        height = min(self.height, rows - y)
        if width <= 0 or height <= 0:
            raise InvalidRegion(f"region {self.as_str()} lies outside {cols}x{rows}")
        return Region(x, y, width, height)

    def as_dict(self) -> dict:
        return {"x": self.x, "y": self.y,
                "width": self.width, "height": self.height}

    def as_str(self) -> str:
        return f"{self.x},{self.y},{self.width},{self.height}"
