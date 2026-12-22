"""Hidden-string discovery (K5): encodings, bit-shifts and ranking.

Two kinds of search:

* plain byte runs (ASCII / UTF-8 subset) and UTF-16LE/BE runs, with the exact
  byte offset of every hit;
* the same ASCII search applied to all eight bit-shift alignments, because
  payloads are often written into a bit offset rather than a byte boundary.

``shift_stream`` realigns a stream whose bits start at an offset of ``k`` within
each byte: payload byte ``i`` is ``(raw[i] << k) | (raw[i+1] >> (8 - k))``. The
last byte of the stream is lost by the shift, which is why the scan also reads
the unshifted stream.
"""
from __future__ import annotations

import re

import numpy as np

_PRINTABLE_RUN = rb"[\x20-\x7e\t\r\n]{%d,}"
_UTF16_LE_RUN = rb"(?:[\x20-\x7e]\x00){%d,}"
_UTF16_BE_RUN = rb"(?:\x00[\x20-\x7e]){%d,}"
_BASE64_BLOB = re.compile(r"^[A-Za-z0-9+/]{16,}={0,2}$")

_MAX_COLLECTED = 5000
_DEFAULT_MAX_BYTES = 64 * 1024 * 1024


def shift_stream(raw: bytes, bits: int) -> bytes:
    """Rotate the whole bit stream left by ``bits`` (0-7), dropping the last byte."""
    bits %= 8
    if bits == 0 or len(raw) < 2:
        return raw
    arr = np.frombuffer(raw, dtype=np.uint8)
    # uint8 shifts wrap modulo 256, which is exactly the bit-stream rotation;
    # staying in uint8 halves peak memory on large inputs.
    out = ((arr[:-1] << bits) | (arr[1:] >> (8 - bits))).astype(np.uint8)
    return out.tobytes()


def tags(text: str) -> list[str]:
    found = []
    low = text.lower()
    if any(marker in low for marker in ("flag{", "ctf{", "htb{", "picoctf{")):
        found.append("flag")
    if "http://" in low or "https://" in low:
        found.append("url")
    if re.search(r"[A-Za-z]:\\|/bin/|/etc/|\\users\\", text, re.IGNORECASE):
        found.append("path")
    if _BASE64_BLOB.match(text):
        found.append("base64")
    if text.startswith(("PK\x03\x04", "%PDF", "\x89PNG")):
        found.append("signature")
    return found


def score_text(text: str) -> float:
    """Ranking heuristic: printable ratio plus evidence of a real payload."""
    if not text:
        return 0.0
    printable = sum(1 for ch in text if " " <= ch <= "~")
    score = printable / len(text)
    low = text.lower()
    if any(marker in low for marker in ("flag{", "ctf{", "htb{", "picoctf{")):
        score += 3.0
    if "http://" in low or "https://" in low:
        score += 1.5
    if re.search(r"[A-Za-z]:\\|/bin/|/etc/|\\users\\", text, re.IGNORECASE):
        score += 1.0
    if _BASE64_BLOB.match(text):
        score += 1.0
    if text.startswith(("PK\x03\x04", "%PDF", "\x89PNG")):
        score += 1.0
    if len(text) >= 40:
        score += 0.5
    return score


def _entry(text: str, encoding: str, bit_shift: int, offset: int) -> dict:
    return {
        "text": text,
        "encoding": encoding,
        "bit_shift": bit_shift,
        "offset": offset,
        "length": len(text),
        "score": score_text(text),
        "tags": tags(text),
    }


def scan(raw: bytes, min_length: int = 5, limit: int = 200,
         max_bytes: int = _DEFAULT_MAX_BYTES) -> dict:
    """Find candidate strings, ranked. Returns results plus a truncation flag."""
    oversized = len(raw) > max_bytes
    if oversized:
        raw = raw[:max_bytes]

    results: list[dict] = []
    ascii_pattern = re.compile(_PRINTABLE_RUN % min_length)
    for bits in range(8):
        data = raw if bits == 0 else shift_stream(raw, bits)
        for match in ascii_pattern.finditer(data):
            text = match.group().decode("ascii", "ignore").strip()
            if len(text) >= min_length:
                results.append(_entry(text, "ascii", bits, match.start()))
        if len(results) > _MAX_COLLECTED:
            break

    utf16_chars = max(2, min_length // 2)
    for encoding, pattern in (
        ("utf-16-le", _UTF16_LE_RUN % utf16_chars),
        ("utf-16-be", _UTF16_BE_RUN % utf16_chars),
    ):
        for match in re.finditer(pattern, raw):
            text = match.group().decode(encoding, "ignore").replace("\x00", "").strip()
            if len(text) >= utf16_chars:
                results.append(_entry(text, encoding, 0, match.start()))

    seen: set[tuple[str, str]] = set()
    unique: list[dict] = []
    for entry in results:
        key = (entry["encoding"], entry["text"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(entry)

    unique.sort(key=lambda item: (-item["score"], -item["length"]))
    return {
        "results": unique[:limit],
        "found": len(unique),
        "truncated": oversized or len(unique) > limit,
        "bit_shifts": 8,
        "min_length": min_length,
    }
