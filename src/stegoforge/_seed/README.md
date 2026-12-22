# Seed drafts (quarantined)

Two modules salvaged from the earlier attempt at this project, kept out of the package
namespace so they cannot be imported by accident.

| File | What it contains | State |
|---|---|---|
| `core.py` | Magic-byte sniffing, `sha256`, Shannon entropy, Pillow loading, image info, EXIF tag dump, PNG chunk walk, container-end/trailer detection, channel arrays, bit-plane array/image/stats, LSB byte/text extraction, string discovery with offsets, one-shot `analyze()` returning an `Analysis` dataclass | Draft, untested against real fixtures |
| `carve.py` | 19 embedded-file signatures, `find_signatures`, `carve_payload`, `zip_extent` via EOCD | Draft, untested |

**Status: reference only.** `PLAN.md` P1–P3 rewrite these into `formats/`, `analysis/` and
`carve/` with tests; anything that survives a test can be lifted, the rest should not be
trusted. They are here so the logic is not lost again, not because they are a foundation.

Known gaps in the drafts: no chunk CRC validation, no JPEG parsing at all, no alpha/palette
LSB paths, no bit-order variants in the LSB sweep, no size caps, no ZIP member listing, and
`analyze()` performs string scanning over the whole file in one pass (fine for a 1 MB CTF
image, wrong for a 40 MB photo).
