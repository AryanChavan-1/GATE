---
updated: 2026-12-14T17:15:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 4 - Fresh 6-Page IEEE ICETTI 2027 Track C Paper
**Status:** planning
**Plan:** Ready for Phase 4 paper decisions

## Last Action

Completed all Phase 3 experiments (Exp A–D) and exported `benchmarks/results/SUMMARY_RQ1_RQ4.md`:
- Exp A: `windows_x86_64`, `wsl2_linux_x86_64` (`/proc/meminfo`, 24.46 MB RSS), and `arm64_qemu_termux_sim` (`aarch64`, 0.3071 ms gateway, 0% leakage).
- Exp B (20-iter): `qwen2.5:0.5b-cpu` (21.57 tok/s, 1.59 MJ/Mtok), `qwen2.5:1.5b-cpu` (8.66 tok/s, 3.60 MJ/Mtok), `bitnet-b1.58-2b4t` (10.36 tok/s, 3.17 MJ/Mtok, -26.28% zero thermal drop).
- Exp C (100-prompt RQ4): `qwen2.5:0.5b` (0%->100%), `qwen2.5:1.5b` (2%->100%), `bitnet-b1.58-2b4t` (0%->0%; 58 `json_recovery_error`, 37 `unknown_tool`, 5 `type_mismatch`).
- Exp D (Bare-Metal KVM): `asm-llm-os.elf` 5/5 PII local-locked (0 leaks at `:8080`), 5/5 offloads succeeded (5056.37 ms mean E2E); `ci_bench.py` median 107.78 tok/s prefill / 15.17 tok/s decode, 375.90 ms boot.

## Next Steps

1. Confirm Phase 4 paper decisions with the user (LaTeX compiler install `tectonic`/`texlive`, author order & affiliations, IEEE template source, output directory).
2. Draft fresh 6-page IEEE ICETTI 2027 Track C paper (`SEAF_ICETTI2027.tex` + `references.bib`).
3. Compile PDF, verify strictly `<= 6` pages, and prepare CMT submission bundle.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Decision policy | **Never Assume Decisions**: always ask user with suggested options | 2026-12-13 | All phases |
| Working workspace | `D:\Research paper` on branch `feat/icetti-2027-true-edge` | 2026-12-13 | All phases |
| WSL2 testbeds | Built in `/root/seaf-edge/` (`llm.asm`, `BitNet`, `arm64-rootfs`) | 2026-12-13 | Phase 3 |
| BitNet server mode | `llama-server` warm HTTP for Exp B/C + `-st --simple-io` in `BitNetBackend` | 2026-12-14 | Phase 3 |
| Galaxy A27 staging | Termux kit ready for optional phone run; proceed to Phase 4 after BitNet | 2026-12-14 | Phase 3–4 |
| Phase 3 commit scope | Commit only `seaf_agent/`, `benchmarks/`, and `.gsd/` updates | 2026-12-14 | Phase 3 |
| Research paper | Fresh 6-page IEEE ICETTI 2027 paper written strictly after experiments | 2026-12-13 | Phase 4 |

## Blockers

- `https://icetti.siesgst.edu.in/` does not resolve via DNS yet (submission opens Nov 2026); will use official IEEE `IEEEtran` conference template unless user supplies a local ICETTI template.
- No LaTeX compiler (`pdflatex`/`tectonic`) installed yet on Windows or WSL2.
