# StegoForge — measured results

Deep-check run: **2026-11-05**. Every number below was measured on this machine.
The methodology and reproduction commands are included; estimates are labelled.

## Environment

| Item | Value |
|---|---|
| OS | Windows (win32) |
| Python | 3.13.12 |
| Pillow | 12.1.0 |
| NumPy | 2.4.2 |
| Tests | pytest + pytest-cov |
| Package | stegoforge 0.1.0, editable install |

## 1. Test and code health

| Metric | Result |
|---|---|
| Tests | **96 passed** in 0.77 s |
| Coverage | **85%** — 625 statements, 92 missed |
| Lint | **ruff clean** (E, F, I, UP, B) |
| Python LOC | ~2,000 across `src/`, `tests/`, `scripts/` |
| Fixtures | 10 deterministic fixtures; all parse |
| Sweep matrix | 60 RGB configs, 84 RGBA configs, 20 bit-0-only |
| Signature table | 15 prefixes covering 10 distinct types |

### Coverage by module

| Module | Coverage |
|---|---|
| `sniff.py`, `errors.py` | 100% |
| `analysis/lsb.py` | 98% |
| `analysis/region.py` | 95% |
| `formats/png.py` | 95% |
| `analysis/bitplanes.py` | 94% |
| `analysis/strings.py` | 89% |
| `formats/jpeg.py` | 87% |
| `scan.py` | 87% |
| `analysis/channels.py` | 82% |
| `cli.py` | 0% — no CLI tests |
| **Total** | **85%** |

## 2. Scan performance

Single-run wall clock; expect roughly ±20% variance on the larger cases.

![Scan latency by image size](latency_vs_size.png)

| Case | Pixels | File | Structure | Strings | Sweep | Full scan | No-LSB |
|---|---|---|---|---|---|---|---|
| 1 MP PNG | 1.0 MP | 10 KB | 0.000 s | 0.006 s | 0.340 s | **0.39 s** | 0.009 s |
| 4 MP PNG | 4.0 MP | 28 KB | 0.000 s | 0.012 s | 1.259 s | **1.36 s** | 0.018 s |
| 12 MP PNG | 12.0 MP | 68 KB | 0.000 s | 0.028 s | 4.817 s | **4.62 s** | 0.057 s |
| 12 MP JPEG | 12.0 MP | 327 KB | 0.033 s | 0.075 s | 4.412 s | **4.92 s** | 0.164 s |
| 4 MP noise PNG | 4.0 MP | 11737 KB | 0.018 s | 2.601 s | 2.329 s | **4.09 s** | 2.406 s |
| 24 MP PNG | 24.0 MP | 109 KB | 0.000 s | 0.031 s | 7.337 s | **8.04 s** | 0.098 s |

The 12 MP quick path (bit 0 only, 20 configs) took **1.19 s**, against 3.6–4.9 s for
the full 60-config sweep. At 24 MP the no-LSB path took 0.10 s, so the sweep is
essentially the entire cost.

## 3. Memory

| Workload | Peak working set |
|---|---|
| 12 MP full sweep (60 configs) | **236.8 MB** |
| 12 MP quick (bit 0, 20 configs) | **236.4 MB** |
| 60 MB file (mostly appended) | **416.6 MB** |

![Peak memory by workload](peak_memory.png)

Peaks are process working sets from isolated runs, so they include the Python, Pillow
and NumPy baseline plus image construction. Quick and full sweeps at 12 MP peak at the
same level (236 MB): decoded image arrays dominate, and the sweep reuses buffers.

## 4. Capacity: how large a file can it analyse?

| Limit | Value |
|---|---|
| Hard input cap | **64 MiB** (67,108,864 bytes), checked before parsing |
| 65 MB file | Rejected with `CapExceeded` in ~0 ms |
| 60 MB file | Accepted: **11.8 s**, **416.6 MB** peak |
| Largest image tested | **24 MP** (6000×4000): 8.0 s full, 0.10 s no-LSB |
| Pillow pixel ceiling | 89,478,485 px before a warning; hard error at 2× |

Practical tiers:

- **Fast (≤2 s):** up to 12 MP with the bit-0 quick sweep, or `--no-lsb` on a small file.
- **Comfortable (≤5 s, ~240 MB):** 12 MP full sweep.
- **Heavy (8–15 s, 300–420 MB):** 24 MP images or files near the 64 MiB cap.

The bottleneck depends on the input: pixel-heavy images spend time in the LSB sweep
(60 configurations over every pixel), while byte-heavy files spend it in the eight-pass
string scan at roughly **0.2 s per MB** of raw data. Synthetic gradient images compress
extremely well, so the benchmark file sizes understate that cost for real photographs.

## 5. Robustness

| Fuzz outcome | Count |
|---|---|
| Inputs tried | 831 |
| Typed `StegoForgeError` failures | 709 |
| Accepted / benign | 122 |
| **Uncaught exceptions** | **0** |

![Fuzz outcomes](fuzz_outcomes.png)

The pass truncated every fixture at ~50 points, flipped 25 random bytes per fixture,
and threw 30 random blobs at the scanner. Before the deep check, 108 of these leaked
raw Pillow `OSError`/`UnidentifiedImageError`; decoding now raises the typed
`DecodeFailure`, and the rerun is clean.

## 6. Feature completeness

Of the 24 features on the v1 cut line (`FEATURES.md` §10): **5 complete in core form,
7 partial, 12 not started.**

![Feature status](feature_status.png)

| Phase | Status |
|---|---|
| P0 skeleton, packaging, CI | Complete |
| P1 structure parsing | Complete |
| P2 metadata + strings | Strings complete; metadata/EXIF absent |
| P3 layers, workbench, region | Cores complete; UI views absent |
| P4 extraction + decode chain | LSB sweep complete; carving and decoding absent |
| P5 deep format + diff | Partial: maps, COM, trailing data, table dumps |
| P6 hints, reports, batch | Only the `scan` text summary |
| P7 dashboard | Stub — `stegoforge ui` exits 3 |
| P8 evaluation harness | Not started |

By the plan's 27-evening budget, roughly **10–11 evenings are represented** and about
**15–16 remain**.

## 7. Known gaps and untested areas

- CI is configured for Windows/Ubuntu and Python 3.11/3.13 but has not run on GitHub.
- All measurements are from Windows and Python 3.13 only.
- Fixtures cover truecolour, indexed and 1-bit PNG plus baseline/progressive JPEG;
  16-bit, 4-bit and Adam7 PNG variants are not in the corpus.
- No real-photograph corpus exists, so string-scan costs on realistic 12 MP photos are
  extrapolated from the 11.5 MB noise case.
- `cli.py` has 0% test coverage; command paths were exercised manually.
- There is no evaluation harness, so no accuracy, top-3 recall, or false-positive-rate
  numbers exist yet. The résumé claims stay on hold until those are measured.

## 8. Reproduce

```bash
python -m pytest -q
python -m pytest -q --cov=stegoforge --cov-report=term
python -m ruff check src tests scripts
stegoforge scan tests/fixtures/generated/lsb_rgb.png
python scripts/make_results.py
```

`make_results.py` regenerates this file, `benchmarks.csv` and the four charts from the
recorded measurements. The benchmark and fuzz harnesses themselves were ad-hoc scripts
from the deep-check run; their inputs and results are documented above.

## 9. Chart index

| File | Type | Shows |
|---|---|---|
| `latency_vs_size.png` | Line (log y) | Full scan vs no-LSB latency across 1–24 MP |
| `peak_memory.png` | Bar | Peak working set for three workloads |
| `feature_status.png` | Donut | v1 feature counts: 5 / 7 / 12 |
| `fuzz_outcomes.png` | Stacked horizontal bar | 831 fuzz inputs by outcome |
