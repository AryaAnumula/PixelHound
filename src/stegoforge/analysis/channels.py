"""Channel isolation (K3): named planes plus arithmetic views.

Everything returns plain numpy arrays so the CLI, the report and the Streamlit
dashboard all render the same data. A ``Region`` can be applied by the caller
before or after extraction; the arrays are rows x cols.
"""
from __future__ import annotations

import io
import zlib

import numpy as np
from PIL import Image

from ..errors import CapExceeded, DecodeFailure


def load(raw: bytes) -> Image.Image:
    """Decode bytes into a fully loaded Pillow image, or raise a typed error."""
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except Image.DecompressionBombError as exc:
        raise CapExceeded(f"image exceeds Pillow's pixel limit: {exc}") from exc
    except (OSError, ValueError, SyntaxError, zlib.error) as exc:
        raise DecodeFailure(f"image data could not be decoded: {exc}") from exc
    return image


def split(image: Image.Image) -> dict[str, np.ndarray]:
    """Named channel planes for the image's mode."""
    mode = image.mode
    if mode == "P":
        return {"P": np.asarray(image)}
    if mode == "1":
        return {"1": np.asarray(image.convert("L"))}
    if mode == "L":
        return {"L": np.asarray(image)}
    if mode == "LA":
        arr = np.asarray(image)
        return {"L": arr[..., 0], "A": arr[..., 1]}
    if mode == "RGB":
        arr = np.asarray(image)
        return {"R": arr[..., 0], "G": arr[..., 1], "B": arr[..., 2]}
    if mode == "RGBA":
        arr = np.asarray(image)
        return {"R": arr[..., 0], "G": arr[..., 1],
                "B": arr[..., 2], "A": arr[..., 3]}
    if mode == "CMYK":
        arr = np.asarray(image)
        return {"C": arr[..., 0], "M": arr[..., 1],
                "Y": arr[..., 2], "K": arr[..., 3]}
    rgb = np.asarray(image.convert("RGB"))
    return {"R": rgb[..., 0], "G": rgb[..., 1], "B": rgb[..., 2]}


def arithmetic(planes: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """R-G, R+G-B and R^G, clipped to 8 bits. Empty when RGB is unavailable."""
    if not {"R", "G", "B"} <= planes.keys():
        return {}
    r = planes["R"].astype(np.int16)
    g = planes["G"].astype(np.int16)
    b = planes["B"].astype(np.int16)
    return {
        "R-G": np.clip(r - g, 0, 255).astype(np.uint8),
        "R+G-B": np.clip(r + g - b, 0, 255).astype(np.uint8),
        "R^G": (r ^ g).astype(np.uint8),
    }


def to_png(array: np.ndarray) -> bytes:
    """Encode a 2D plane as a greyscale PNG for display or download."""
    plane = np.ascontiguousarray(array.astype(np.uint8))
    buf = io.BytesIO()
    Image.fromarray(plane, mode="L").save(buf, format="PNG")
    return buf.getvalue()
