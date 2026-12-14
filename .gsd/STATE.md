---
updated: 2026-12-14T17:34:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 4 - Complete (Verified)
**Status:** complete
**Plan:** Plan 4.1 complete — `paper/SEAF_ICETTI2027.pdf` compiled & verified (5 pages <= 6-page limit)

## Last Action

Generated publication figures (`paper/figures/fig_exp_b_thermal.pdf`, `paper/figures/fig_exp_c_tool_calling.pdf`), drafted `paper/SEAF_ICETTI2027.tex` and `paper/references.bib` (16 citations, single author Aryan S. Chavan, `IEEEtran` conference format), compiled `paper/SEAF_ICETTI2027.pdf` via TeX Live 2023 (`pdflatex` + `bibtex`), and visually verified all 5 pages.

## Next Steps

1. Optional: Run `bash benchmarks/termux_kit/setup_and_run_termux.sh` on a physical Samsung Galaxy A27 when available and append physical phone metrics if desired.
2. When `https://icetti.siesgst.edu.in/` goes live (submissions open Nov 20, 2026; deadline Jan 15, 2027), double-check any conference-specific copyright footer and submit `paper/SEAF_ICETTI2027.pdf` via CMT.
3. Push `feat/icetti-2027-true-edge` to `origin` when ready.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Decision policy | **Never Assume Decisions**: always ask user with suggested options | 2026-12-13 | All phases |
| Working workspace | `D:\Research paper` on branch `feat/icetti-2027-true-edge` | 2026-12-13 | All phases |
| WSL2 testbeds | Built in `/root/seaf-edge/` (`llm.asm`, `BitNet`, `arm64-rootfs`) | 2026-12-13 | Phase 3 |
| BitNet server mode | `llama-server` warm HTTP for Exp B/C + `-st --simple-io` in `BitNetBackend` | 2026-12-14 | Phase 3 |
| Galaxy A27 staging | Termux kit ready for optional phone run; proceed to Phase 4 after BitNet | 2026-12-14 | Phase 3–4 |
| Phase 3 commit scope | Commit only `seaf_agent/`, `benchmarks/`, and `.gsd/` updates | 2026-12-14 | Phase 3 |
| Paper compiler | TeX Live (`pdflatex`/`IEEEtran`) in WSL2 (`5` pages verified) | 2026-12-14 | Phase 4 |
| Paper author | Single author: **Aryan S. Chavan** (`Universal Skilltech University, Vasai, Mumbai`) | 2026-12-14 | Phase 4 |
| Paper figures | Matplotlib PDF plots from `benchmarks/results/*.json` + TikZ diagram | 2026-12-14 | Phase 4 |

## Blockers

- None.
