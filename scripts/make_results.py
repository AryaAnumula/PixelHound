"""Generate results/README.md, benchmarks.csv and four charts.

All numbers are the ones recorded by the deep-check run on 2026-11-05.
Run from anywhere: ``python scripts/make_results.py``.
"""
from __future__ import annotations

import csv
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

BLUE = "#1f77b4"
GREEN = "#2ca02c"
AMBER = "#e6a700"
RED = "#d62728"
ORANGE = "#ff7f0e"

CASES = [
    {"case": "1 MP PNG", "width": 1000, "height": 1000, "mp": 1.0, "fmt": "PNG",
     "file_kb": 10, "parse_s": 0.000, "strings_s": 0.006, "sweep_s": 0.340,
     "full_s": 0.391, "no_lsb_s": 0.009, "candidates": 0},
    {"case": "4 MP PNG", "width": 2000, "height": 2000, "mp": 4.0, "fmt": "PNG",
     "file_kb": 28, "parse_s": 0.000, "strings_s": 0.012, "sweep_s": 1.259,
     "full_s": 1.361, "no_lsb_s": 0.018, "candidates": 0},
    {"case": "12 MP PNG", "width": 4000, "height": 3000, "mp": 12.0, "fmt": "PNG",
     "file_kb": 68, "parse_s": 0.000, "strings_s": 0.028, "sweep_s": 4.817,
     "full_s": 4.622, "no_lsb_s": 0.057, "candidates": 0},
    {"case": "12 MP JPEG", "width": 4000, "height": 3000, "mp": 12.0, "fmt": "JPEG",
     "file_kb": 327, "parse_s": 0.033, "strings_s": 0.075, "sweep_s": 4.412,
     "full_s": 4.918, "no_lsb_s": 0.164, "candidates": 0},
    {"case": "4 MP noise PNG", "width": 2000, "height": 2000, "mp": 4.0, "fmt": "PNG",
     "file_kb": 11737, "parse_s": 0.018, "strings_s": 2.601, "sweep_s": 2.329,
     "full_s": 4.088, "no_lsb_s": 2.406, "candidates": 0},
    {"case": "24 MP PNG", "width": 6000, "height": 4000, "mp": 24.0, "fmt": "PNG",
     "file_kb": 109, "parse_s": 0.000, "strings_s": 0.031, "sweep_s": 7.337,
     "full_s": 8.035, "no_lsb_s": 0.098, "candidates": 0},
]

MEMORY = [
    {"label": "12 MP full sweep (60 configs)", "peak_mb": 236.8},
    {"label": "12 MP quick (bit 0, 20 configs)", "peak_mb": 236.4},
    {"label": "60 MB file (mostly appended)", "peak_mb": 416.6},
]

SIZES = [1, 4, 12, 24]
FULL_S = [0.39, 1.36, 4.62, 8.04]
NO_LSB_S = [0.009, 0.018, 0.057, 0.098]

FEATURE_COUNTS = [5, 7, 12]
FEATURE_LABELS = ["Complete (5)", "Partial (7)", "Not started (12)"]

FUZZ_TYPED = 709
FUZZ_ACCEPTED = 122
FUZZ_UNCAUGHT = 0


def performance_table() -> str:
    header = ("| Case | Pixels | File | Structure | Strings | Sweep | Full scan | No-LSB |\n"
              "|---|---|---|---|---|---|---|---|\n")
    rows = []
    for case in CASES:
        rows.append(
            f"| {case['case']} | {case['mp']:.1f} MP | {case['file_kb']} KB | "
            f"{case['parse_s']:.3f} s | {case['strings_s']:.3f} s | "
            f"{case['sweep_s']:.3f} s | **{case['full_s']:.2f} s** | "
            f"{case['no_lsb_s']:.3f} s |")
    return header + "\n".join(rows)


def memory_table() -> str:
    rows = [f"| {item['label']} | **{item['peak_mb']:.1f} MB** |" for item in MEMORY]
    return "| Workload | Peak working set |\n|---|---|\n" + "\n".join(rows)


REPORT = f"""# StegoForge — measured results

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

{performance_table()}

The 12 MP quick path (bit 0 only, 20 configs) took **1.19 s**, against 3.6–4.9 s for
the full 60-config sweep. At 24 MP the no-LSB path took 0.10 s, so the sweep is
essentially the entire cost.

## 3. Memory

{memory_table()}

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
"""


def write_csv() -> None:
    fields = ["case", "width", "height", "megapixels", "format", "file_kb",
              "parse_s", "strings_s", "sweep_s", "full_s", "no_lsb_s", "candidates"]
    with (RESULTS / "benchmarks.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for case in CASES:
            writer.writerow({
                "case": case["case"],
                "width": case["width"],
                "height": case["height"],
                "megapixels": case["mp"],
                "format": case["fmt"],
                "file_kb": case["file_kb"],
                "parse_s": case["parse_s"],
                "strings_s": case["strings_s"],
                "sweep_s": case["sweep_s"],
                "full_s": case["full_s"],
                "no_lsb_s": case["no_lsb_s"],
                "candidates": case["candidates"],
            })


def latency_chart() -> None:
    fig, ax = plt.subplots(figsize=(9.2, 5.4))
    ax.plot(SIZES, FULL_S, marker="o", markersize=7, linewidth=2.4, color=BLUE,
            label="Full scan: structure + strings + 60 LSB configs")
    ax.plot(SIZES, NO_LSB_S, marker="s", markersize=6, linewidth=2.0, color=GREEN,
            label="No-LSB: structure + strings only")
    ax.axhline(2.0, color=RED, linestyle="--", linewidth=1.4,
               label="2 s triage target")
    for x, y in zip(SIZES, FULL_S, strict=True):
        ax.annotate(f"{y:.2f} s", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=9, color=BLUE, fontweight="bold")
    for x, y in zip(SIZES, NO_LSB_S, strict=True):
        ax.annotate(f"{y:.3f} s", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=8.5, color=GREEN)
    ax.set_xticks(SIZES)
    ax.set_xticklabels([f"{size} MP" for size in SIZES])
    ax.set_xlabel("Image size (megapixels)")
    ax.set_yscale("log")
    ax.set_ylim(0.006, 20)
    ax.set_yticks([0.01, 0.1, 1, 2, 10])
    ax.set_yticklabels(["0.01", "0.1", "1", "2", "10"])
    ax.minorticks_off()
    ax.set_ylabel("Wall-clock time (seconds, log scale)")
    ax.set_title("Scan latency grows with image size; the LSB sweep dominates")
    ax.legend(frameon=False, loc="upper left")
    fig.text(0.01, 0.01, "PNG gradients, single run, Windows/Python 3.13; no-LSB "
             "includes decode + eight shift passes", fontsize=8, color="#666666")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(RESULTS / "latency_vs_size.png", dpi=150, facecolor="white")
    plt.close(fig)


def memory_chart() -> None:
    labels = ["12 MP\nfull sweep\n(60 configs)", "12 MP\nquick\n(bit 0, 20 configs)",
              "60 MB file\n(mostly appended data)"]
    values = [item["peak_mb"] for item in MEMORY]
    colors = [BLUE, BLUE, ORANGE]
    fig, ax = plt.subplots(figsize=(8.6, 5.0))
    bars = ax.bar(labels, values, color=colors, width=0.58)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 9, f"{value:.1f} MB",
                ha="center", fontsize=10, fontweight="bold")
    ax.set_ylabel("Peak working set (MB)")
    ax.set_title("Peak memory by workload")
    ax.set_ylim(0, 470)
    handles = [Patch(facecolor=BLUE, label="12 MP image scans"),
               Patch(facecolor=ORANGE, label="60 MB file with appended data")]
    ax.legend(handles=handles, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(RESULTS / "peak_memory.png", dpi=150, facecolor="white")
    plt.close(fig)


def feature_chart() -> None:
    colors = [GREEN, AMBER, RED]
    fig, ax = plt.subplots(figsize=(8.0, 5.0))
    wedges, _texts, autotexts = ax.pie(
        FEATURE_COUNTS, colors=colors, startangle=90, counterclock=False,
        wedgeprops={"width": 0.38, "edgecolor": "white", "linewidth": 2},
        autopct=lambda pct: f"{pct:.0f}%", pctdistance=0.79,
        textprops={"fontsize": 10, "fontweight": "bold"})
    for autotext, color in zip(autotexts, ["white", "black", "white"], strict=True):
        autotext.set_color(color)
    ax.text(0, 0, "24 v1\nfeatures", ha="center", va="center",
            fontsize=12, fontweight="bold", color="#333333")
    ax.legend(wedges, FEATURE_LABELS, loc="center left", bbox_to_anchor=(0.98, 0.5),
              frameon=False, fontsize=10)
    ax.set_title("v1 feature status: 5 complete, 7 partial, 12 absent")
    fig.tight_layout()
    fig.savefig(RESULTS / "feature_status.png", dpi=150, facecolor="white")
    plt.close(fig)


def fuzz_chart() -> None:
    fig, ax = plt.subplots(figsize=(9.2, 3.6))
    ax.barh(["831 fuzzed inputs"], [FUZZ_TYPED], color=BLUE,
            label=f"Typed error ({FUZZ_TYPED})")
    ax.barh(["831 fuzzed inputs"], [FUZZ_ACCEPTED], left=[FUZZ_TYPED], color=GREEN,
            label=f"Accepted ({FUZZ_ACCEPTED})")
    ax.text(FUZZ_TYPED / 2, 0, f"{FUZZ_TYPED} typed errors", ha="center", va="center",
            color="white", fontweight="bold", fontsize=10)
    ax.text(FUZZ_TYPED + FUZZ_ACCEPTED / 2, 0, f"{FUZZ_ACCEPTED}\naccepted",
            ha="center", va="center", color="white", fontweight="bold", fontsize=9)
    ax.set_xlim(0, 840)
    ax.set_xlabel("Number of inputs")
    ax.set_title("Fuzz robustness: 0 uncaught exceptions across 831 inputs")
    handles = [Patch(facecolor=BLUE, label=f"Typed StegoForgeError ({FUZZ_TYPED})"),
               Patch(facecolor=GREEN, label=f"Accepted / benign ({FUZZ_ACCEPTED})"),
               Patch(facecolor=RED, label=f"Uncaught exception ({FUZZ_UNCAUGHT})")]
    ax.legend(handles=handles, frameon=False, loc="upper center",
              bbox_to_anchor=(0.5, -0.38), ncol=3)
    fig.tight_layout()
    fig.savefig(RESULTS / "fuzz_outcomes.png", dpi=150, facecolor="white")
    plt.close(fig)


def main() -> int:
    deterministic = {
        "figure.facecolor": "white",
        "axes.grid": True,
        "grid.alpha": 0.25,
        "font.size": 10.5,
        "axes.titlesize": 13.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "legend.fontsize": 9.5,
    }
    plt.rcParams.update(deterministic)

    RESULTS.mkdir(parents=True, exist_ok=True)
    write_csv()
    latency_chart()
    memory_chart()
    feature_chart()
    fuzz_chart()
    (RESULTS / "README.md").write_text(REPORT, encoding="utf-8")

    for path in sorted(RESULTS.iterdir()):
        print(f"{path.name:24s} {path.stat().st_size:>8d} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
