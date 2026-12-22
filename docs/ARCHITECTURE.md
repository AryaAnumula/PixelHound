# Architecture

How the pieces fit, so the code can be written once instead of re-shaped three times.
Nothing here is implemented yet; this is the contract.

## 0. Delivery form: a local application, not a website

This is settled (ADR-010): the tool is a **desktop application with a browser-rendered UI**, not
a hosted service.

- `stegoforge ui` starts Streamlit bound to `127.0.0.1` on a free port and opens the default
  browser. Closing the window or Ctrl-C stops it. Nothing listens on a routable interface.
- There is no hosting, no reverse proxy, no accounts, no server-side storage, no telemetry.
  "Web UI" describes the rendering, not a service.
- `stegoforge scan | report | batch` is the headless surface, so the same core works in a
  pipeline without the UI.
- Packaging for v1: `pipx install .` or a venv with a `stegoforge.bat` shortcut. A single-file
  `StegoForge.exe` (PyInstaller) is the follow-up, tracked as Q7 in `DECISIONS.md`.

| Form | Verdict |
|---|---|
| Local Streamlit app + CLI | **Chosen** — image grids and zoom come free, ~10 MB, one dependency the résumé already claims |
| Native GUI (Tkinter/PySide) | Rejected — zoomable image grids and panning are a lot of hand-rolled work; PySide adds 60 MB+ and its own packaging pain |
| Electron | Rejected — ships a whole Chromium to render the same HTML |
| Hosted website | Rejected — contradicts offline/evidence handling; a CTF player is offline anyway |

## 1. Principles that shape the code

- **One analysis core, three surfaces.** CLI, Streamlit UI and report all call the same functions. The UI never has logic the CLI lacks.
- **Parse first, then analyse.** Structure (chunks, segments) is a separate, testable layer; analyzers consume that model rather than re-reading bytes.
- **Findings, not prints.** Every check returns data (`Finding`), and rendering happens at the edge (terminal, UI, report). This is what makes JSON output, batch mode and testing cheap.
- **Read-only input.** Bytes in memory, artifacts out to `out/`.
- **Fail loudly.** Missing support or malformed structure raises a typed error that the report surfaces; it never becomes an empty result.

## 2. Module map

```
src/stegoforge/
├── __init__.py            # version, public API re-exports
├── errors.py              # UnsupportedFormat, TruncatedStructure, CapExceeded, ToolFailure
├── sniff.py               # magic-byte detection, extension-vs-content mismatch
├── formats/
│   ├── png.py             # chunk walker, IHDR/PLTE/tRNS/IDAT/text/eXIf, zlib handling
│   ├── jpeg.py            # segment walker, DQT/SOF/DHT/SOS/APPn/COM, EXIF, thumbnail
│   └── exif.py            # shared EXIF/XMP/ICC parsing on top of Pillow
├── analysis/
│   ├── metadata.py        # K2: normalised metadata records per format
│   ├── channels.py        # K3: channel arrays, channel arithmetic
│   ├── bitplanes.py       # K4: plane extraction + per-plane statistics
│   ├── lsb.py             # N3/N4/N15: sweep, extraction, scoring, region-scoped
│   ├── strings.py         # K5: ASCII/UTF-8/UTF-16, bit-shifts, ranking
│   ├── decode.py          # N17: base64 → zlib/gzip → single-byte XOR → hex chain
│   ├── diff.py            # N16: pixel diff, changed-region boxes, before/after values
│   ├── entropy.py         # byte entropy, per-region entropy, signature sniffing of regions
│   └── transforms.py      # N9: invert/brightness/threshold/upscale/rotate workbench
│   # no steganalysis module: quantitative detection was cut in FEATURES.md §7
├── carve/
│   ├── signatures.py      # N2: embedded signature scan
│   ├── archives.py        # N2: ZIP member listing, bounded recursion
│   └── extract.py         # N1: appended region, carve to out/
├── hints/
│   ├── engine.py          # K8: rule registry, ranking, dedupe
│   └── rules.py           # one small function per rule, each with why/next-step text
├── report/
│   ├── text.py            # K9: writeup-ready TXT
│   ├── json_out.py        # N12: stable schema
│   └── bundle.py          # N13: zip of report + selected artifacts + command log
├── external/
│   ├── base.py            # Tool contract: detect, build argv, parse, timeout
│   ├── steghide.py
│   ├── binwalk.py
│   ├── zsteg.py
│   └── foremost.py
├── api.py                 # analyze(raw, name) -> AnalysisBundle   (single entry point)
├── cli.py                 # argparse: scan/layers/strings/carve/report/batch/tools
└── ui/
    ├── app.py             # Streamlit: tabs over AnalysisBundle
    └── components.py      # image grid, finding table, severity chips
```

## 3. Data model

```python
@dataclass(frozen=True)
class Finding:
    check: str            # stable id: "png.idat.trailing", "jpeg.eoi.appended", "lsb.sweep"
    severity: str         # info | low | medium | high
    title: str
    detail: str
    offset: int | None
    length: int | None
    evidence: dict        # hex preview, entropy, decoded text, parsed fields
    next_step: str | None # exact command or UI action

@dataclass(frozen=True)
class Layer:              # a generated image artifact
    name: str             # "bitplane:R:0", "channel:G", "transform:invert"
    image: PIL.Image      # in memory, written to out/ only on demand
    params: dict
    sha256: str

@dataclass
class AnalysisBundle:
    name: str
    sha256: str
    size: int
    format: str
    structure: dict       # format-specific parse tree
    metadata: dict
    strings: list[dict]
    findings: list[Finding]
    hints: list[Hint]
    errors: list[str]     # non-fatal problems, surfaced in the report
    tool_results: dict    # external tool outputs, keyed by tool
    timings: dict         # per-stage milliseconds, quoted in the perf claim
```

`AnalysisBundle` is what the CLI serialises, the UI renders and the report prints. It is
also the golden-file fixture format for tests.

## 4. Pipeline

```
bytes ──sniff──▶ format plugin ──parse──▶ structure model
                                   │
                    analyzers (registry, ordered) ──▶ findings
                                   │
                    hint rules (match findings) ──▶ hints
                                   │
                    optional external tools ──▶ tool_results
                                   │
                    report writers (txt / json / bundle)
```

Analyzers are functions `fn(ctx) -> list[Finding]` registered in a list; each declares the
formats it applies to. Adding a check means adding a function and one registry line, not
editing a 900-line `analyze()`.

Context passed to analyzers: `raw`, `structure`, `image` (lazy), `caps` (size limits),
`errors` (append-only), `region` (optional `Region(x, y, w, h)` applied to pixel-domain work,
N15), `preset` (`quick` | `deep`, which decides whether the full sweep runs, N18), and
`rng`/`seed` if anything is sampled.

Region is the reason pixel-domain checks take an image argument instead of reading `raw`:
the same function runs on the crop, and the report records the rectangle so a reader can
reproduce it. Quick mode is a preset over the analyzer list, not a separate code path.

## 5. Adapter contracts

**Format plugin**

```python
class FormatPlugin(Protocol):
    name: str
    def sniff(self, raw: bytes) -> bool: ...
    def parse(self, raw: bytes) -> dict: ...      # raises TruncatedStructure
```

**External tool**

```python
class ExternalTool(Protocol):
    name: str
    def available(self) -> bool: ...               # PATH probe, no install attempts
    def argv(self, path: Path, **opts) -> list[str]: ...
    def parse(self, stdout: str, stderr: str, code: int) -> list[Finding]: ...
    timeout_s: float                                # default 30, never unbounded
```

Absence is a **first-class result**, not an error: the report says "steghide not found on
PATH; install with …; native LSB extraction covered bits 0–2" and continues.

Windows is the target platform and three of the four tools do not exist there, so adapters are
strictly additive — see `FEATURES.md` §8 for the per-tool reality table. Rules that follow:
no `sh -c`, no POSIX-only paths (`/tmp`, `/dev/*`), no assumption that a tool's exit code is
meaningful, and no feature whose only implementation is an external Linux binary.

**Hint rule**

```python
def rule_appended_archive(bundle) -> Hint | None:
    ...
```

Each rule returns at most one `Hint` with `why` (the finding ids it came from) and
`next_step`. Rules that fire without evidence are bugs; the evaluation harness counts them.

## 6. Limits and performance budgets

| Budget | Value | Rationale |
|---|---|---|
| Input size | 64 MB hard cap (`CapExceeded` above) | A CTF image is never that big; stops accidental OOM |
| Generated layers | At most 16 materialised at once | 8 planes × 4 channels is 32 full-size images; generate on demand |
| String scan | Chunked, 8 MB windows with 64-byte overlap | Constant memory on large files |
| Full sweep (12 MP PNG) | Target < 10 s single-thread | Above that, the UI needs progress rather than silence |
| External tool | 30 s timeout, output capped at 1 MB | Prevents a hung `foremost` freezing the app |
| Recursion (archives) | Depth ≤ 2, visited-hash guard | Nested-zip bombs are a real CTF thing |

## 7. Dependency policy

| Dependency | Kind | Why |
|---|---|---|
| `Pillow` | required | Decoding, transforms, EXIF plumbing |
| `numpy` | required | Plane maths, bit packing, statistics |
| `streamlit` | required for UI, optional for CLI | Dashboard claim |
| `opencv-python` | optional extra `[qr]` | N10 only; 60 MB download is not worth imposing on everyone |
| `pytest` | dev | Tests |

Standard library does the rest: `zlib` for PNG, `zipfile` for archive listing,
`hashlib`, `subprocess`, `argparse`, `mmap`.

No network libraries. No database. No web framework beyond Streamlit.

## 8. Surfaces and parity

| Capability | CLI | UI |
|---|---|---|
| Full analysis | `stegoforge scan img.png` | Upload tab |
| Structure + metadata | `--section structure,metadata` | Structure / Metadata tabs |
| Layers | `layers --all --out out/` | Channels & planes tab, per-layer download |
| Strings | `strings --min-len 4 --shifts all` | Strings tab with filter box |
| Carve | `carve --signatures --extract` | Carve tab with download buttons |
| Report | `report --format txt,json --bundle` | Report tab + download |
| Batch | `batch <dir> --json out/` | not exposed (CLI-only, deliberate) |

Exit codes: `0` clean, `1` findings at or above `--fail-on` severity, `2` usage error,
`3` unreadable/unsupported input. Batch mode never exits non-zero on a single bad file —
it records the failure and continues.

## 9. Testing hooks the design must keep

- `api.analyze(bytes)` is pure, so every test is `bytes in → bundle out`, no Streamlit, no temp files.
- A **test-only embedder** (`tests/support/embed.py`) writes LSB, appended and palette payloads with known ground truth, so recall is measured rather than assumed.
- Golden JSON snapshots per fixture keep finding ids and offsets stable across refactors.
- Truncation tests: every fixture is also parsed after being cut at 10 random offsets, and must raise `TruncatedStructure` rather than hang or return partial nonsense.
