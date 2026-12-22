# StegoForge

A local image steganography and forensics toolkit for CTF triage: point it at a PNG or
JPEG, get back everything the file is willing to tell you — structure, metadata, hidden
strings, LSB payloads, appended data, embedded archives — plus a ranked hint list and a
writeup-ready report.

**Status: in progress.** P0/P1 are complete (packaging, CI, PNG and JPEG structure
parsing) and the first analysis cores are in place: hidden strings, channels, bit
planes, the LSB sweep and a working `stegoforge scan`. Carving, the decode chain,
reports, the dashboard and the evaluation harness are still ahead — see
[docs/PLAN.md](docs/PLAN.md) for what each phase still owns.

## Why it exists

- **CTF triage:** the first five minutes of an image/stego challenge are always the same
  dozen checks. Automate them, rank what is interesting, and produce something you can
  paste into a writeup.
- **Forensics:** show where a file has been altered or had data appended, with offsets and
  hashes rather than a vibe.
- **Résumé:** the project was drafted for a résumé bullet, but that bullet stays off the
  document until every claim is backed by a shipped feature and a measured number. See
  [docs/RESUME_ALIGNMENT.md](docs/RESUME_ALIGNMENT.md).

## Form and platform

**A local application, not a website.** `stegoforge ui` starts the interface on `127.0.0.1` and
opens it in the default browser; closing the terminal ends it. The same core runs headless as
`stegoforge scan`, so it can sit in a pipeline without the UI. Nothing is hosted, nothing is
uploaded, no accounts exist.

**Windows is the target, and it has to work with nothing installed.** This matters because the
tools people associate with this task are mostly Linux-only: `zsteg` is a Ruby gem, `foremost`
is a Linux binary, and `binwalk`'s extraction step expects POSIX utilities. Requiring WSL is not
an application. So the CTF-critical work — LSB sweeps, bit planes, channel isolation, string
recovery, signature carving, archive listing, hints — is implemented natively in Python, and
the external tools are optional adapters that are used only if they happen to be on `PATH`.
The one honest gap is encrypted DCT-domain payloads (steghide/outguess style): extracting
those needs the real binary, so the tool prints the exact command and runs it if present.

## Non-negotiables

1. **Offline.** No uploads, no telemetry, no network calls, ever. Evidence never leaves the machine.
2. **Explainable findings.** Every finding carries an offset, a byte count and the check that produced it. No black-box scores.
3. **Fail loudly.** An unsupported format, a truncated chunk or a missing field is reported as an error, never silently treated as "nothing found".
4. **Non-destructive.** Read-only against the input; anything written goes to `out/`.
5. **Degrade gracefully.** External tools (steghide, zsteg, foremost) are used when present; native Python paths cover the same ground when they are not.

## Map of this folder

| Path | What lives here |
|---|---|
| `docs/FEATURES.md` | Every proposed feature, what is kept from the résumé version, what is added, what is cut and why; plus the Windows-versus-Linux tool reality table |
| `docs/ARCHITECTURE.md` | Module tree, data model, pipeline, adapter contracts, performance budgets |
| `docs/PLAN.md` | Phased build plan, acceptance criteria, evaluation harness, risks |
| `docs/RESUME_ALIGNMENT.md` | Résumé bullet → feature → evidence mapping, and the measurements still missing |
| `docs/DECISIONS.md` | Decision log (ADRs) and the open questions that need an answer |
| `src/stegoforge/` | Package: `formats/`, `analysis/`, `carve/`, `hints/`, `report/`, `external/`, `ui/` |
| `tests/` | `unit/`, `integration/`, `fixtures/` (generated stego images committed small, large ones scripted) |
| `results/` | Measured statistics, benchmark CSV and four generated charts — start at `results/README.md` |
| `eval/` | Corpus builder and the measurement harness that produces the numbers quoted on the résumé |
| `scripts/` | One-off helpers (fixture generation, corpus download, icon/asset prep) |
| `out/` | Generated reports and artifacts (git-ignored) |

## Read in this order

1. `docs/FEATURES.md` — decide the scope.
2. `docs/PLAN.md` — the order of work and what "done" means for each phase.
3. `docs/ARCHITECTURE.md` — how it is put together, before writing code.

## Quick start

```bash
pip install -e ".[dev]"
stegoforge scan challenge.png
```

`scan` prints the container format, pixel dimensions, CRC status, any bytes after the
end of the container with their exact offset, ranked hidden strings, and the top LSB
configurations. `--no-lsb` skips the sweep (fast path), `--max-bit N` widens it, and
`--limit N` shows more results. Everything is local and read-only.
