---
updated: 2026-12-15T00:50:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 4 - Complete (Verified with Live Galaxy A27 5G Hardware Data)
**Status:** complete
**Plan:** Plan 4.1 renamed & verified — `paper/GATE_ICETTI2027.pdf` (**GATE: Grounded Architecture for Tiered Edge**, 6 pages <= 6-page ICETTI 2027 limit) compiled cleanly in IEEEtran format incorporating live Samsung Galaxy A27 5G (`SM-A276B`) Exp A–D benchmarks, ARM64 `bitnet.cpp` NEON DotProd + `-t 4` findings, updated vector figures, clean `Fig. 1` routing, and Track C deployment scenarios.

## Last Action

Renamed the paper, figures, and summary report from `SEAF-SDA` to **`GATE` (Grounded Architecture for Tiered Edge)** (keeping `seaf_agent/` code stable), fixed `Fig. 1`'s `Sanitized Tier-3 (Post-Redaction)` path to route cleanly beneath the bottom row without crossing `Scoped Memory`/`NPU-Safe RAG`, replaced `SEAF_ICETTI2027.*` with `paper/GATE_ICETTI2027.{tex,pdf}`, and verified all 6 rendered pages via TeX Live 2023 (`pdflatex` + `bibtex`).

## Next Steps

1. When `https://icetti.siesgst.edu.in/` goes live (submissions open Nov 20, 2026; deadline Jan 15, 2027), double-check any conference-specific copyright footer and submit `paper/GATE_ICETTI2027.pdf` via CMT.
2. Push `feat/icetti-2027-true-edge` to `origin` when ready.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Decision policy | **Never Assume Decisions**: always ask user with suggested options | 2026-12-13 | All phases |
| Working workspace | `D:\Research paper` on branch `feat/icetti-2027-true-edge` | 2026-12-13 | All phases |
| Framework rename | Renamed paper/figures/docs to **`GATE`** (**Grounded Architecture for Tiered Edge**), `GATE_ICETTI2027.{tex,pdf}`; kept `seaf_agent/` code stable | 2026-12-15 | Paper & Docs |
| WSL2 testbeds | Built in `/root/seaf-edge/` (`llm.asm`, `BitNet`, `arm64-rootfs`) | 2026-12-13 | Phase 3 |
| BitNet server mode | `llama-server` warm HTTP for Exp B/C + `-st --simple-io` in `BitNetBackend` | 2026-12-14 | Phase 3 |
| Galaxy A27 5G benchmarks | Full Exp A–D via Termux + ARM64 `llama.cpp`/`bitnet.cpp` (`-t 4 -ngl 0`, `5.0 W`) + `adb reverse :8080` to WSL2 `llm.asm` | 2026-12-14 | Results |
| Paper preservation | Updated `SEAF_ICETTI2027.tex`/`.pdf` (6 pp) with Galaxy A27 5G data + Track C scenarios on user request | 2026-12-15 | Phase 4 |
| Phase 3 commit scope | Commit only `seaf_agent/`, `benchmarks/`, and `.gsd/` updates | 2026-12-14 | Phase 3 |
| Paper compiler | TeX Live (`pdflatex`/`IEEEtran`) in WSL2 (`5` pages verified) | 2026-12-14 | Phase 4 |
| Paper author | Single author: **Aryan S. Chavan** (`Universal Skilltech University, Vasai, Mumbai`) | 2026-12-14 | Phase 4 |
| Paper figures | Matplotlib PDF plots from `benchmarks/results/*.json` + TikZ diagram | 2026-12-14 | Phase 4 |

## Blockers

- None.
