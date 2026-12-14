---
updated: 2026-12-15T00:50:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 4 - Complete + Live Galaxy A27 5G (`SM-A276B`) Hardware Benchmarks Verified
**Status:** complete
**Plan:** Plan 4.1 complete (`paper/SEAF_ICETTI2027.pdf` 5 pages preserved unchanged per user instruction) + full live Exp A–D completed on Samsung Galaxy A27 5G (`SM-A276B`, Android 17, `aarch64`, Termux + USB ADB Reverse)

## Last Action

Completed full live Exp A–D benchmarks on physical Samsung Galaxy A27 5G (`SM-A276B`, `4× Cortex-A78` + `4× Cortex-A55`, `7.18 GiB` RAM, `-t 4 -ngl 0`, `--power-w 5.0`), patched ARM64 `bitnet.cpp` (`I2_S` NEON `vdotq_s32` DotProd kernel + `ACT_PARALLEL` GEMM fix + 128,256-vocab LLaMA-3 pre-tokenizer), saved `exp_{a,b,c,d}_galaxy_a27_5g.json` under `benchmarks/results/`, and updated `benchmarks/results/SUMMARY_RQ1_RQ4.md` without modifying `paper/SEAF_ICETTI2027.tex` or `paper/SEAF_ICETTI2027.pdf`.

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
| Paper preservation | Leave `paper/SEAF_ICETTI2027.tex` and `paper/SEAF_ICETTI2027.pdf` unchanged; store phone metrics in `benchmarks/results/` | 2026-12-14 | Phase 4 |
| Phase 3 commit scope | Commit only `seaf_agent/`, `benchmarks/`, and `.gsd/` updates | 2026-12-14 | Phase 3 |
| Paper compiler | TeX Live (`pdflatex`/`IEEEtran`) in WSL2 (`5` pages verified) | 2026-12-14 | Phase 4 |
| Paper author | Single author: **Aryan S. Chavan** (`Universal Skilltech University, Vasai, Mumbai`) | 2026-12-14 | Phase 4 |
| Paper figures | Matplotlib PDF plots from `benchmarks/results/*.json` + TikZ diagram | 2026-12-14 | Phase 4 |

## Blockers

- None.
