---
updated: 2026-12-13T16:52:00+05:30
---

# Project State

## Current Position

**Milestone:** ICETTI-2027-Track-C
**Phase:** 3 - Testbed Provisioning & Experiments (Exp A–D)
**Status:** planning
**Plan:** Ready for Phase 3 testbed decisions

## Last Action

Completed Phase 2 true-edge upgrades in `seaf_agent/` (`config.py`, `telemetry.py`, `hardware_adapter.py`, `sycl_adapter.py`, `orchestrator.py`, `sovereign_connector.py`, `tools/filters.py`, `critic.py`, `gateway.py`, `rag.py`, `cli.py`, `tests/test_true_edge.py`). Verified `18 passed, 1 skipped` in system Python (headless CLI RSS `26.86 MB`).

## Next Steps

1. Confirm Phase 3 testbed provisioning decisions with the user (WSL2 `bitnet.cpp` + QEMU `llm.asm`, Galaxy A27 physical availability / Termux vs ADB).
2. Execute Plan 3.1: Provision WSL2 testbeds and run PC CPU / bare-metal benchmarks (Exp C & Exp D).
3. Execute Plan 3.2: Provision Galaxy A27 Termux kit and run Exp A–D.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Working workspace | Clone `SDA` into `D:\Research paper` | 2026-12-13 | All phases |
| Baseline commit | Committed `app.py` & `critic.py` (`4607c17`) in `D:\New folder (2)` | 2026-12-13 | Phase 1 |
| Testbed provisioning | Build Galaxy A27 & x86-64 bare-metal `llm.asm` from scratch | 2026-12-13 | Phase 3 |
| Research paper | Fresh 6-page IEEE ICETTI 2027 paper written strictly after experiments | 2026-12-13 | Phase 4 |
| Phase 2 package scope | Upgrade `seaf_agent/` only; target Track C benchmarks at `seaf_agent/` | 2026-12-13 | Phase 2–3 |
| Adapter consolidation | Consolidate shared tables in `hardware_adapter.py`, import in `sycl_adapter.py` | 2026-12-13 | Phase 2 |
| Sub-2B JSON gate | Stdlib validator in `tools/filters.py` + wire into `critic.py` + CLI hook for Exp C | 2026-12-13 | Phase 2–3 |
| Tier-3 TMO/ECLD routing | Deterministic latency/energy heuristic scorer post-PII-sanitization + override flag | 2026-12-13 | Phase 2–3 |
| Python dependencies | Keep headless core stdlib-only (`psutil` optional); optional `.venv` for RAG/LangGraph | 2026-12-13 | Phase 2–3 |
| Phase 2 commit | Commit Phase 2 source, tests, `.gitignore`, and `.gsd/` on `feat/icetti-2027-true-edge` | 2026-12-13 | Phase 2–3 |
| WSL2 testbed | Provision `bitnet.cpp` and QEMU/KVM `llm.asm` in WSL2 `Ubuntu-24.04` | 2026-12-13 | Phase 3 |
| Galaxy A27 staging | Build self-contained Termux kit + validate ARM64 user-space via WSL2 `qemu-aarch64` | 2026-12-13 | Phase 3 |
| Exp C sub-2B models | Pull `qwen2.5:1.5b` and benchmark `qwen2.5:0.5b`, `qwen2.5:1.5b`, `BitNet b1.58 2B4T` | 2026-12-13 | Phase 3–4 |

## Blockers

- [ ] Samsung Galaxy A27 (Termux/ADB) and x86-64 KVM host not yet provisioned: will build WSL2/QEMU-KVM appliance and Termux runner kit from scratch in Phase 3.

## Concerns

- `D:\New folder (2)\Agentic AI\micro_sda\.venv` had no `pytest` installed; check system Python 3.13.3 packages or create a dedicated `.venv` in `D:\Research paper`.

## Session Context

`D:\Research paper` now holds the cloned `SDA` repo + GSD (`v1.6.0`) + Ponytail (`v4.8.4`) + the 3 ICETTI/SEAF handoff files. Ollama already has `qwen2.5:0.5b`, `qwen2.5-coder:7b`, `phi4-mini:latest`, `nomic-embed-text:latest`, and `deepseek-r1:7b` cached locally, and WSL2 `Ubuntu-24.04` is installed.
