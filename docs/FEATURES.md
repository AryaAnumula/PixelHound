# Feature Decisions

Status: revision 3, 2026-10-28. Changes from rev 2: delivery form and scope settled (rev 2),
plus a set of features added because they make the tool better rather than because the résumé
asks for them (rev 3, §6b).

Feature IDs are stable across revisions. Gaps in the numbering are deliberate — a missing ID
means that feature was cut and now appears in §7 with its reason. Reusing an ID for something
else would make older notes lie.

## 1. How to read this

Priority: **M** must-have for v1 · **S** should-have for v1 · **C** could-have (backlog) · **X** cut.

## 2. Scope decision: what this tool is

The original motivation was a CTF — pull an image apart fast, find the payload, move on. That
is the target, and it settles most arguments:

- **In:** structure, metadata, channels, bit planes, strings, LSB configurations that
  challenges actually use, appended data, embedded archives, JPEG/PNG oddities, visual
  inspection, hints, reports.
- **Out:** anything whose purpose is to *estimate* steganography rather than extract it.
  Chi-square, RS and sample-pair analysis produce a probability, not a flag, and they fire on
  ordinary photographs. A CTF solver does not need them and a screener will ask why they are
  there. Same for tool fingerprinting: guessing "possibly F5" without being able to prove it
  is noise wearing a lab coat.
- **Out:** anything whose only justification is "it is technically interesting". Filter-byte
  covert channels, DQT-table anomaly scoring and ancillary-chunk value analysis are real
  research topics and near-zero CTF value.

The rule applied to every candidate: *would this change what the user does next on a real
challenge file?* If no, it does not ship.

## 3. What the résumé claims, and does it survive?

| # | Claim | Verdict |
|---|---|---|
| R1 | "local image steganography and forensic toolkit for fast CTF triage" | Keep — this is now the whole product statement |
| R2 | "metadata extraction" | Keep, including the JPEG EXIF thumbnail |
| R3 | "RGB channel isolation" | Keep, extend to alpha, palette index and channel arithmetic |
| R4 | "bit-plane inspection" | Keep, with statistics and downloads |
| R5 | "hidden string discovery" | Keep, with UTF-16 and bit-shift search |
| R6 | "one Streamlit dashboard" | Keep — as a **local app**, launched on 127.0.0.1 |
| R7 | "integrated Steghide, Binwalk, zsteg, Foremost" | **Reworded** — see §8. On Windows three of four do not exist, so native implementations carry the load and the adapters become optional |
| R8 | "auto-generated hint engine" | Keep |
| R9 | "exportable TXT reports" | Keep, plus JSON and a Markdown writeup snippet |

## 4. Decision summary

| Bucket | IDs | Notes |
|---|---|---|
| Keep + harden | K1–K9 | The résumé feature set, each with acceptance criteria |
| Add — extraction | N1–N6, N9, N12–N14 | Depth that solves real challenges |
| Add — workflow | N15–N18, N20 | Improvements that make it pleasant and fast to use; not résumé-driven |
| Optional / later | N10, N11, N19 | QR decode, passphrase/XOR helpers, session save/load |
| Cut | N7, N8, X8–X11 | Estimates and trivia that add noise instead of answers |

## 5. Keep + harden (v1)

| ID | Feature | Pri | Acceptance criteria |
|---|---|---|---|
| K1 | PNG chunk map / JPEG segment map | M | Every chunk or segment with type, offset, declared length, CRC status; unknown types flagged, not skipped |
| K2 | Metadata extraction | M | EXIF IFD0/ExifIFD/GPS, XMP, ICC description, text chunks, JFIF, COM; JPEG EXIF thumbnail extracted and saved |
| K3 | Channel isolation | M | R, G, B, A, palette-index views; arithmetic R−G, R+G−B, R⊕G; every view downloadable |
| K4 | Bit-plane inspection | M | 8 planes × every channel; grid + single view; set-bit fraction per plane |
| K5 | Hidden strings | M | ASCII/UTF-8/UTF-16LE/BE with offsets; all 8 bit-shifts; ranked flags/paths/base64/commands; explicit truncation note |
| K6 | Streamlit dashboard | M | Local app on 127.0.0.1: upload → tabs → downloads; no outbound connection, no accounts |
| K7 | External tool adapters | S | `steghide`/`binwalk`/`zsteg`/`foremost` detected on PATH; run with timeout when present; when absent, the exact command is shown instead. Never required |
| K8 | Hint engine | M | Ranked hints, each citing the finding(s) it came from, plus the next command; ~10 rules |
| K9 | TXT report | M | Deterministic; hashes, structure, metadata, findings, strings, hints, tool versions, timings |

## 6. Add — extraction depth that earns its place

| ID | Feature | Pri | Why it earns a slot | Acceptance criteria |
|---|---|---|---|---|
| N1 | Appended-data detection + carving | M | The most common CTF trick: bytes after `IEND`/`EOI` | Offset, length, entropy, sniffed type; payload saved to `out/` |
| N2 | Embedded signature scan + ZIP listing | M | ZIP/PDF/PNG hidden inside the image; listing members beats carving blind | ≥12 signatures past offset 0; ZIP member names/sizes; recursion depth ≤ 2 with cycle guard |
| N3 | LSB sweep with ranking | M | Replaces "try bits until something happens" with one pass | Channel subsets (single, RGB, RGBA), bits 0–2, MSB/LSB bit order, interleaved and sequential, RGB and BGR; scored by printable ratio, signature hit and `stegano`-style length prefix; top N with snippets and the exact config |
| N4 | Alpha and palette LSB | M | Where PNG tools hide payloads precisely because people only check RGB | Alpha-plane LSB extraction; palette-index bit extraction; unused/duplicate PLTE entries reported |
| N5 | PNG internals | M | The parts of PNG that actually carry hidden data | Decompressed scanline dump; data after the zlib stream end; non-contiguous or post-`IEND` IDAT; correct unpacking for 1/2/4/16-bit; interlace (Adam7) pass handling |
| N6 | JPEG internals | M | The parts of JPEG that actually carry hidden data | `COM` payloads as text and hex; bytes after `EOI`; padding bytes between markers; `DQT`/`SOF`/`DHT` **dumped, not scored**; EXIF thumbnail extracted and diffed against the main image |
| N9 | Visual workbench | M | Half of CTF image work is looking, not parsing | Invert, brightness/contrast, autocontrast, threshold, nearest-neighbour upscale, rotate/flip, channel preview, pixel inspector (x, y, values, bits) |
| N12 | Batch/dir scan + JSON | S | A CTF bundle is usually 3–10 files; also makes the CLI scriptable | `stegoforge scan <dir>` → per-file JSON + one summary; a bad file never aborts the run |
| N13 | Deterministic reporting | S | Reproducibility is what separates forensics from guessing | Same input → byte-identical report; command log included |
| N14 | Size caps and budgets | S | A 12 MP photo must not hang the app | 64 MB input cap; streaming string scan; full sweep on 12 MP under the stated budget |

## 6b. Add — workflow improvements (not résumé-driven)

These exist because using the tool on a real challenge showed the gap, not because a bullet
needed filling. They are the difference between a toolbox and something you reach for first.

| ID | Feature | Pri | Why it earns a slot | Acceptance criteria |
|---|---|---|---|---|
| N15 | **Region-scoped analysis** | M | Payloads hide in a corner; re-analysing a full 12 MP image to check a 200×200 area is wasteful and slow | Rectangle selection in the UI and `--region x,y,w,h` in the CLI; pixel-domain checks (channels, planes, LSB sweep, transforms) run on the crop while structure/metadata stay whole-file; the region is recorded in the report |
| N16 | **Diff mode** | M | Many challenges hand you an original and a modified image; the answer is the difference | Compare against a reference file: per-pixel diff image, a count of changed pixels, bounding boxes of changed regions, and a before/after value at any clicked pixel. Identical files must report zero diffs |
| N17 | **Payload decode chain** | M | The extracted bytes are usually one hop from the flag: base64, zlib, gzip, single-byte XOR | For every extracted blob and interesting string, try base64 → zlib/gzip → single-byte XOR (all 255 keys, scored by printable ratio) → hex, to depth 3; show the chain and each step's output; refuse to claim a decode that does not clear a printable threshold |
| N18 | **Quick vs deep presets** | M | Triage should be instant; completeness should be a choice | `--quick` (structure, metadata, appended, signatures, strings, bit 0) targets < 2 s on 12 MP; `--deep` runs the full sweep. UI defaults to quick with an explicit "deep scan" button |
| N20 | **Writeup snippet export** | S | The end product of a CTF is a writeup; retyping offsets is a waste | Markdown fragment with hashes, the decisive finding(s), offsets, and the commands run — copyable and pasteable into a writeup |

Deliberately **not** added, despite being tempting: a plugin marketplace, cloud sync, a
"challenge dashboard", or anything that stores history. Those slow down the first five minutes
and add maintenance for no CTF benefit.

## 7. Cut, and why

| ID | Cut | Reason |
|---|---|---|
| N7 | Chi-square / RS / sample-pair steganalysis | Produces a probability, not a payload; fires on benign photos; a CTF solver never needs it |
| N8 | Embedder fingerprinting ("possibly F5") | Unprovable guesses; the cost of being wrong in a report is worse than saying nothing |
| N10 | QR/barcode decode | Genuinely useful occasionally, but it is a `cv2` extra — optional, not v1 |
| N11 | Passphrase wordlists, XOR crib-drag | Partly superseded by the decode chain (N17); the rest depends on a tool usually absent on Windows |
| X8 | `DQT`/`DHT` anomaly scoring | DCT-domain stego detection has no reliable signature; dumping tables is honest, scoring them is not |
| X9 | Filter-byte covert channel, recompression comparison | Real but vanishingly rare; adds code paths and false positives |
| X10 | Ancillary chunk *value* analysis (gAMA/cHRM/sBIT semantics) | Display is enough; interpreting colour metadata has no CTF payoff |
| X11 | Video/audio/PDF/document/network stego, cloud, accounts, ML | Different decoders and different products; contradicts offline + explainable |

## 8. Platform reality: Windows first, no Linux terminal

The app must be *useful with zero external dependencies on a plain Windows machine*, because
the alternative — asking the user to open WSL and run Ruby gems — is not an application, it is
homework.

| Tool | What people use it for | On Windows | Our answer |
|---|---|---|---|
| **zsteg** | LSB extraction across configurations | Ruby gem; effectively Linux/macOS | Native LSB sweep (N3, N4) |
| **binwalk** | Signatures, entropy, extraction | Binary exists; extraction depends on Linux utilities | Native signature scan + carving + ZIP listing (N1, N2) |
| **foremost** | File carving by header/footer | Linux C tool, no Windows build | Native carving for signatures we can size correctly |
| **steghide** | DCT-domain embed/extract with passphrase | Third-party Windows builds exist, not dependable | Adapter only (K7); exact command shown when absent |
| **exiftool** | Metadata | Windows executable available | Not needed — Pillow covers the fields we surface |

1. **Every headline feature has a native path.** Adapters are additive.
2. **One honest gap:** encrypted DCT-domain payloads cannot be extracted without the real tool.
3. **No shelling out to Linux.** No `sh -c`, no POSIX-only paths, no assumption that exit codes mean something.

## 9. Extraction matrix (as shipped)

### PNG

| Structure | What we pull | Pri |
|---|---|---|
| Signature + `IHDR` | Dimensions, bit depth, colour type, interlace, compression/filter method | M |
| `PLTE` / `tRNS` | Palette entries, unused and duplicate entries; per-index alpha values | M |
| `IDAT` | Raw bytes, zlib integrity, decompressed scanlines, data after zlib end, non-contiguous/post-`IEND` IDAT | M |
| `tEXt` / `zTXt` / `iTXt` | Keyword/value, compressed text decoded | M |
| `eXIf` | Full EXIF parse (shared with JPEG) | M |
| `iCCP`, `gAMA`, `cHRM`, `sRGB`, `pHYs`, `tIME` | Displayed only | S |
| Unknown/private chunks | Type, length, entropy, hex preview, critical-chunk flag | M |
| CRC and ordering | CRC mismatches, duplicated mandatory chunks, chunks after `IEND` | M |
| Trailing bytes | Offset, length, entropy, type, carving | M |
| Bit depth 1/2/4/16 | Correct unpacking — a 1-bit PNG is often hidden text | M |
| Adam7 interlace | Per-pass extraction so offsets are right | S |

### JPEG

| Structure | What we pull | Pri |
|---|---|---|
| `SOI` / `EOI` | Sizes; bytes after `EOI` | M |
| `APP0` (JFIF) | Version, density, thumbnail presence | M |
| `APP1` EXIF/XMP | IFD0, ExifIFD, GPS, MakerNote dump, **embedded thumbnail extracted and diffed** | M |
| `APP2` ICC / `APP13` IRB | Profile description; IPTC/8BIM blocks | C |
| `APPn` (other) | Type, length, hex preview, entropy | M |
| `COM` | Payload as text and bytes | M |
| `DQT` / `SOF` / `DHT` | Dumped for inspection, explicitly not scored | S |
| `SOS` + scans | Scan count, restart interval, padding between markers | S |
| DCT coefficients | Not reachable with Pillow — documented blind spot | X |

## 10. v1 cut line

Ship v1 when K1–K9, N1–N6, N9, N12–N14 and N15–N18 are implemented and tested, with N20
folded into the report work. That is the full CTF workflow on Windows with nothing installed.

Phase budgets are in `PLAN.md`; they sum to **27 evenings**, of which the résumé features are
about 14 and the rest is the extraction depth and the workflow work above.

## 11. Open questions

See `DECISIONS.md` §3. Delivery form and scope are settled (ADR-010 to ADR-013); packaging
(Q7) is the only item that blocks a phase start.
