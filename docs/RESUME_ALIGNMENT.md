# Résumé Alignment

The résumé lists StegoForge as one of three projects. This document keeps the tool and the
claim in sync: every bullet maps to shipped features, and the numbers that would strengthen it
are named with the phase that produces them.

## 1. Bullets as they appear on the résumé (rev 3)

> - Built a local **image steganography and forensics toolkit** for CTF triage: parses PNG chunks and JPEG segments, then surfaces metadata, RGB/alpha/palette channels, **all 8 bit planes** and bit-shifted strings in one Streamlit dashboard.
> - Implemented a **ranked LSB sweep** across channel subsets, bits 0–2 and both bit orders, plus a decode chain that unwraps base64, zlib/gzip and single-byte XOR payloads automatically.
> - Wrote payload detection that runs on Windows with **no external tools**: appended-data carving, 19 file signatures, ZIP member listing and EXIF-thumbnail diffing, with optional adapters for Steghide, Binwalk, zsteg and Foremost.
> - Added a **hint engine** where every suggestion cites the finding that produced it, deterministic TXT/JSON reports, and Markdown writeup snippets.

**Deliberately absent: measured accuracy figures.** Numbers that are not measured are the first
thing a competent interviewer probes, and one fabricated percentage costs more than three
strong bullets gain. When P8 runs, one bullet gets a real number (see §3) and it replaces the
weakest of the four.

## 2. Bullet → feature → evidence

| Bullet | Features that back it | Evidence to bring to an interview | Phase |
|---|---|---|---|
| 1. Parses PNG/JPEG, surfaces metadata, channels, planes, strings in a dashboard | K1–K6, N5, N6 | Live demo on a challenge image; the structure tab showing chunk offsets | P1, P2, P3, P7 |
| 2. Ranked LSB sweep + decode chain | N3, N4, N17 | The sweep output naming the winning configuration; a base64(zlib(flag)) chain unwrapped live | P4 |
| 3. Windows-native payload detection, 19 signatures, ZIP listing, thumbnail diff, optional adapters | N1, N2, N16, K7 | Appended ZIP found with offset and member list; the "tool not installed" path shown deliberately | P4, P5 |
| 4. Hint engine citing findings, deterministic reports, writeup snippets | K8, K9, N13, N20 | Two identical report files from two runs; a hint pointing at a specific finding id | P6 |

The counts are checkable: 19 signatures is the `carve/signatures.py` table, 8 bit planes ×
channels is `analysis/bitplanes.py`, "bits 0–2 and both bit orders" is the `lsb.py` sweep
matrix. Each is a number the tool either has or does not, so there is nothing to fudge.

## 3. Measurements to add later (owned by P8)

| Number | Definition | Replaces |
|---|---|---|
| Extraction recall | True carrier configuration + offset appears in the top 3 ranked candidates, over ≥ 60 labelled stego images | The weakest bullet, after P8 |
| Decode accuracy | Fraction of nested-encoding fixtures fully unwrapped; false decodes on random blobs (target zero) | Supports bullet 2 |
| Hint false-positive rate | Hints fired per benign image (target < 0.5) | Nice-to-have footnote in an interview, not on the page |
| Runtime | Quick and deep on 12 MP PNG/JPEG | Supports bullet 1's "fast triage" phrasing |

When a number exists, the sentence to add is:

> "Recovered the true carrier in the top 3 candidates for **N%** of a 60-image labelled corpus, at **M s** per 12 MP image."

## 4. Do not claim

- Any accuracy or detection percentage that the harness has not produced.
- "Detects steghide payloads" — DCT-domain detection is a heuristic; say "flags possible DCT-domain embedding and names the extraction command".
- That the four external tools are required, or that they work on a stock Windows machine.
- Statistical steganalysis results of any kind (chi-square, RS, sample-pair) — cut in `FEATURES.md` §7.
- QR/barcode decoding, until N10 is built.
- Network, cloud, multi-user or ML capability; the offline design forbids the first three and the scope cut forbids the fourth.

## 5. Interview answers to have ready

| Question | The answer that holds up |
|---|---|
| "Isn't this just zsteg/binwalk with a GUI?" | Neither runs on a plain Windows machine — zsteg is a Ruby gem, foremost is a Linux binary, binwalk's extraction needs POSIX utilities. The sweep, carving, parsing, hints and reporting are native Python; the adapters are for people who already have the tools. |
| "What can't it find?" | DCT-coefficient payloads (needs a coefficient decoder), encrypted payloads without the passphrase, anything hidden in a recompressed carrier. Say it before they ask. |
| "Why Python for binary parsing?" | `zlib`, `zipfile` and `struct` are the actual parsers; numpy does the hot loop. Prototyping speed matters more than microseconds for a triage tool. |
| "How do you keep the hints from being noise?" | Every hint cites finding ids, and the FP rate is measured on 60 benign images. |
| "Did you test it?" | 60 stego + 60 benign fixtures, golden JSON snapshots per fixture, truncation tests that must raise instead of hanging, CI on Windows and Ubuntu. |
