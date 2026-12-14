---
updated: 2026-12-15T00:50:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 4 - Complete (Verified with Live Galaxy A27 5G Hardware Data)
**Status:** complete
**Plan:** Plan 4.1 updated & verified — `paper/SEAF_ICETTI2027.pdf` compiled in IEEEtran conference format (6 pages <= 6-page ICETTI 2027 limit) incorporating live Samsung Galaxy A27 5G (`SM-A276B`) Exp A–D benchmarks, ARM64 `bitnet.cpp` NEON DotProd + `-t 4` findings, updated vector figures, and Track C deployment scenarios.

## Last Action

Regenerated `paper/figures/fig_exp_b_thermal.pdf` and `paper/figures/fig_exp_c_tool_calling.pdf` via `paper/generate_figures.py` with combined x86 + Galaxy A27 5G results, updated `paper/SEAF_ICETTI2027.tex` cleanly in `IEEEtran` two-column conference format (`\IEEEtriggeratref{8}` balanced last page, `url` hyphen-breaking), compiled `paper/SEAF_ICETTI2027.pdf` (6 pages, 266 KB) via TeX Live 2023 (`pdflatex` + `bibtex`), and visually verified all 6 pages.

## Next Steps

1. When `https://icetti.siesgst.edu.in/` goes live (submissions open Nov 20, 2026; deadline Jan 15, 2027), double-check any conference-specific copyright footer and submit `paper/SEAF_ICETTI2027.pdf` via CMT.
2. Push `feat/icetti-2027-true-edge` to `origin` when ready.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Decision policy | **Never Assume Decisions**: always ask user with suggested options | 2026-12-13 | All phases |
| Working workspace | `D:\Research paper` on branch `feat/icetti-2027-true-edge` | 2026-12-13 | All phases |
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
