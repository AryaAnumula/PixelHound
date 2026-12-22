# Build Plan

Sequenced so every phase ends with something demonstrable, and so the numbers quoted on a
résumé come from the evaluation harness rather than from optimism.

Estimates assume evenings and weekends, one person, comfortable but not rushed.

## Definition of done for v1

1. `pip install -e .` then `stegoforge scan image.png` produces a useful report with no extra setup on Windows.
2. `stegoforge ui` opens the dashboard on `127.0.0.1`, and every finding can be traced to a check with an offset.
3. Quick mode stays under 2 s on a 12 MP image; deep mode stays inside its budget.
4. `stegoforge diff original.png suspect.png` and the region selector both work on a real challenge pair.
5. Tests green in CI on Windows and Ubuntu; fixtures cover PNG and JPEG, clean and stego, small and large.
6. `eval/` reproduces the corpus metrics on a clean checkout — extraction recall, hint false-positive rate, decode-chain accuracy, runtime.

## Why the extra features

Phases P3–P7 include six things the résumé never asked for (region-scoped analysis, diff mode,
the decode chain, quick/deep presets, the writeup snippet, and the pixel inspector). They were
added because the target user is a person with five minutes and a suspicious PNG, and every one
of them removes a step that would otherwise be done by hand in an external editor. None of them
adds a dependency, and together they are worth about four evenings. `FEATURES.md` §6b is the
closed list: no further "nice" features enter v1.

## Phase budgets

| Phase | Scope | Evenings |
|---|---|---|
| P0 | Skeleton, packaging, CI | 1 |
| P1 | Structure parsing (K1) | 3 |
| P2 | Metadata and strings (K2, K5) | 2 |
| P3 | Layers, workbench, pixel inspector, region plumbing (K3, K4, N9) | 3 |
| P4 | Extraction + decode chain (N1–N4, N15, N17) | 6 |
| P5 | Deep format analysis + diff (N5, N6, N16) | 3 |
| P6 | Hints, reports, batch, writeup snippet (K8, K9, N12, N13, N20) | 3 |
| P7 | Dashboard + presets (K6, K7, N18) | 3 |
| P8 | Evaluation harness (the numbers) | 3 |
| **v1 total** | | **27** |
| P9 | Optional extras (N10, N11, N19) | 3, excluded from v1 |

## Phases

### P0 — Skeleton and hygiene
*Deliverables:* `pyproject.toml` (src layout, extras `ui`/`qr`), `errors.py`, `sniff.py`,
`cli.py` with `--version`, `--help` and a `ui` subcommand that binds 127.0.0.1, GitHub Actions
(ruff + pytest on Windows and Ubuntu), `scripts/gen_fixtures.py` stub.
*Exit:* fresh clone → `pip install -e .` → `stegoforge --version` works; CI green.
*Estimate:* 1 evening.

### P1 — Structure parsing (K1)
*Deliverables:* `formats/png.py` (chunk walk, CRC, IHDR/PLTE/tRNS/text/eXIf, ordering and
post-`IEND` checks), `formats/jpeg.py` (segment walk, DQT/SOF/DHT/SOS/APPn/COM), `CLI: structure`.
*Exit:* every corpus file parses; truncated files raise `TruncatedStructure`; golden JSON
snapshots frozen.
*Estimate:* 3 evenings.

### P2 — Metadata and strings (K2, K5)
*Deliverables:* `formats/exif.py`, `analysis/metadata.py`, `analysis/strings.py` with all 8
bit-shifts, UTF-16LE/BE and interesting-string ranking; `CLI: metadata`, `CLI: strings`.
*Exit:* a flag planted in a `tEXt` chunk, in EXIF `UserComment`, and a 1-bit-shifted copy are
all found and correctly located.
*Estimate:* 2 evenings.

### P3 — Layers and the workbench (K3, K4, N9)
*Deliverables:* `analysis/channels.py`, `analysis/bitplanes.py`, `analysis/transforms.py`
(invert, brightness/contrast, autocontrast, threshold, nearest upscale, rotate/flip), pixel
inspector data, and a `Region` type threaded through the pixel-domain functions.
*Exit:* all planes and channels render for PNG (incl. 1-bit and 16-bit) and JPEG; a QR hidden in
a bit plane is visually recoverable; a region crop produces identical results to cropping the
file by hand.
*Estimate:* 3 evenings.

### P4 — Extraction and decoding (N1, N2, N3, N4, N15, N17)
*Deliverables:* appended-region detection and carving; signature scan; ZIP member listing with
recursion guard; LSB sweep with scoring and ranking; alpha/palette paths; region-scoped runs;
the decode chain (base64 → zlib/gzip → single-byte XOR → hex, depth 3, printable threshold).
*Exit:* the sweep ranks the true embedding configuration in the top 3 for ≥ 90% of the synthetic
corpus; an appended ZIP is reported with correct offset, length and member list; a
base64(zlib(flag)) blob and a single-byte-XOR blob both decode with the chain shown.
*Estimate:* 6 evenings. **This is the phase that makes the tool useful.**

### P5 — Deep format analysis and diff (N5, N6, N16)
*Deliverables:* PNG: decompressed scanlines, data after the zlib stream end, correct unpacking
for 1/2/4/16-bit, Adam7 handling. JPEG: EXIF thumbnail extraction and diff, `COM` payloads,
padding between markers, `DQT`/`SOF`/`DHT` dump only. Diff mode against a reference image.
*Exit:* payloads hidden in IDAT trailing data and in `COM` are found with correct offsets;
thumbnail-vs-main mismatch reported with both images saved; two identical files diff to zero,
one changed pixel is reported with coordinates and before/after values.
*Estimate:* 3 evenings.

### P6 — Hints, report, batch (K8, K9, N12, N13, N20)
*Deliverables:* `hints/rules.py` (~10 rules for v1), TXT + JSON writers with deterministic
ordering, `batch` command, exit codes, `--bundle`, Markdown writeup snippet.
*Exit:* two runs on the same input produce byte-identical reports; batch over 50 files produces
one summary and never aborts; the snippet pastes into a writeup without editing.
*Estimate:* 3 evenings.

### P7 — Dashboard (K6, K7, N18)
*Deliverables:* `ui/app.py` tabs: Overview, Structure, Metadata, Layers, Strings, Carve, Diff,
Tools, Hints, Report; downloads per artifact; quick/deep toggle; region selector wired to the
same functions the CLI uses.
*Exit:* someone who has never seen the tool goes from upload to "this file has an appended ZIP at
0x1f2a0" without documentation, and quick mode feels instant.
*Estimate:* 3 evenings.

### P8 — Evaluation harness (the numbers)
*Deliverables:* `eval/corpus.py` generating a labelled corpus; `eval/metrics.py` computing
per-class recall/precision and decode accuracy; `eval/results/*.json` committed.
*Exit:* the headline numbers reproduce from a clean checkout with one command.
*Estimate:* 3 evenings. **Do not skip this** — it is what turns "I built a tool" into "I measured
a tool".

### P9 — Optional extras (N10, N11, N19)
*Deliverables:* QR/barcode decode from a selected plane (optional `opencv` extra), passphrase
wordlists for `steghide`/`outguess` when the binary is present, session save/load.
*Exit:* each extra is opt-in, adds no required dependency, and refuses politely when its tool or
library is missing.
*Estimate:* 3 evenings. **Not part of v1.**

## Evaluation harness

**Corpus construction** (all generated locally; nothing collected from the internet):

| Class | How it is made | Ground truth |
|---|---|---|
| LSB RGB, bit 0 | test-only embedder | channel order, bit, payload |
| LSB with length prefix | `stegano`-style writer | payload size |
| Alpha-plane LSB | test-only embedder | plane, bit |
| Palette-index stego | index rewrite | used indices |
| Appended ZIP/PDF/PNG | bytes appended | offset, type, member list |
| EXIF/`tEXt` hidden text | metadata writer | field name |
| Nested encodings | base64, zlib, single-byte XOR, and two-step combinations | plaintext |
| Steghide payload | `steghide embed` (needs WSL/Linux) | passphrase |
| OpenStego payload | jar (needs Java) | passphrase |
| Clean images | synthetic gradients + own photographs | "nothing planted" |

Minimum viable: 60 stego images across the classes, 60 benign images, all ≤ 1 MB so the corpus
stays out of git (a script regenerates it; the seeds are committed).

**Metrics to report**

1. **Extraction recall:** fraction of stego files where the true carrier (config + offset) appears in the top 3 ranked candidates.
2. **Decode accuracy:** fraction of nested-encoding fixtures fully unwrapped, plus the number of false decodes on random blobs (target: zero above the printable threshold).
3. **Hint false-positive rate:** hints fired per benign image (target: < 0.5), because a tool that shouts at every file is worse than no tool.
4. **Runtime:** quick and deep modes, 12 MP PNG and JPEG, single-thread, median of 5.

Report the misses. The CST project's credibility comes from "28.1% safely declined"; the
equivalent here is "N% of carriers were not in the top 3, and here is why".

## Risks

| Risk | Mitigation |
|---|---|
| Scope creep into a general file-forensics suite | `FEATURES.md` §7 cuts are binding; §6b is a closed list |
| External tools missing on Windows | Native paths for every headline feature; adapters optional |
| False positives undermining trust | Measured FP rate, severity labels, every hint carries evidence |
| Large-image performance | Caps and budgets in `ARCHITECTURE.md` §6, enforced in tests and CI |
| Binary fixtures bloating the repo | Fixtures generated by script with committed seeds; only tiny samples committed |
| The decode chain inventing plaintext | Printable-ratio threshold plus a golden test asserting no decode from random bytes |
| Rebuilding from memory and drifting from the résumé claims | `RESUME_ALIGNMENT.md` is the checklist; review it at P6 |

## Seed code on disk

Two draft modules exist from the earlier attempt and have been quarantined in
`src/stegoforge/_seed/` as `core.py` and `carve.py` (see the README there). They are
**unverified drafts**, not a foundation: `core.py` covers sniffing, metadata, PNG chunks,
trailer detection, channels, bit planes, LSB text, strings and entropy; `carve.py` covers
signature scanning, payload carving and ZIP extent. Treat P1–P3 as the phases that rewrite them
properly, keeping any logic that survives tests. Do not count them as phases completed.
