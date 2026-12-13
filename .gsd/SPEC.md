# SPEC.md — SEAF-SDA True-Edge & IEEE ICETTI 2027 (Track C)

> **Status**: `FINALIZED`

## Vision
Expand the Sovereign-Edge Agentic Framework (`SEAF-SDA`, `https://github.com/AryanChavan-1/SDA`) from a 6 GB consumer-laptop GPU prototype into a multi-tier, privacy-invariant true-edge agentic architecture spanning CPU-only mobile/ARM64 devices (Samsung Galaxy A27 / Termux), NPU-safe RAG pipelines, and bare-metal x86-64 Token Appliances (`llm.asm` / `ModelOS`), backed by reproducible RQ1–RQ4 benchmarks and a fresh 6-page IEEE ICETTI 2027 Track C conference paper.

## Goals
1. **True-Edge Codebase Upgrades (`seaf_agent/`)** — Support headless execution (~30 MB RSS), `/proc/meminfo` fallback, 1.58-bit (`BitNet b1.58 2B4T` / `bitnet.cpp`) CPU inference, ARM64/NPU/Android GPU-offload protection (`-ngl 0`), bare-metal HTTP/SSE offload (`llm.asm :8080` / `ModelOS :8000`), NPU-safe RAG ordering/chunking, deterministic sub-2B JSON tool-calling recovery/validation, and TMO/ECLD-style routing strictly downstream of PII invariants.
2. **From-Scratch Experimental Setup & Benchmarking (Exp A–D)** — Build and automate reproducible testbeds from scratch (WSL2 Ubuntu 24.04 / QEMU-KVM bare-metal `llm.asm` appliance + PC CPU + Android/Termux Galaxy A27 setup) and log empirical RQ1–RQ4 metrics (latency, RSS, TTFT, tok/s, P95, thermal stability, MJ/Mtok, JSON recovery pass rate, 0% PII leakage).
3. **Fresh 6-Page IEEE ICETTI 2027 Paper** — After all experiments and benchmarks are verified, author a fresh 6-page IEEE conference manuscript (`Track C: Computing Architecture and System Security`) ahead of the January 15, 2027 deadline.

## Non-Goals (Out of Scope)
- Building a custom bare-metal ARM64 bootloader/OS for a locked Samsung Galaxy A27 (use ARM64 Linux/Termux user-space on phone + x86-64 BIOS/UEFI KVM VM for `llm.asm`).
- Adding speculative dependencies or rewriting `seaf_agent/` in a new framework (follow Ponytail discipline: stdlib-first, smallest correct diff).
- Writing or finalizing the IEEE paper before Exp A–D benchmark runs complete.

## Constraints
- **Invariants 1–3 Must Hold:**
  - Invariant 1 (Zero-Exposure PII): `PII(P) = True => Dest(P) = LOCAL_OFFLINE` (100% containment, `SecurityError` on residual PII).
  - Invariant 2 (Monotone Timelocks): Policy loosening requires mandatory timelock.
  - Invariant 3 (Scope Isolation): Sibling scopes invisible at SQLite query layer (`0%` cross-scope leakage).
- **Conference Limit:** Maximum 6 pages in IEEE conference format (`https://icetti.siesgst.edu.in/`), submission deadline **January 15, 2027**.
- **Environment:** Windows 11 host (`Python 3.13.3`, `Ollama` with `qwen2.5:0.5b`, `qwen2.5-coder:7b`, `phi4-mini`, `nomic-embed-text`, plus `WSL2 Ubuntu-24.04` and `docker-desktop`). Samsung Galaxy A27 & x86-64 KVM host must be provisioned from scratch.

## Success Criteria
- [ ] All unit & contract tests pass in `seaf_agent/tests/` (including new tests for `/proc/meminfo`, `W1.58A8`, Android `-ngl 0`, JSON tool-call recovery/schema gate, and PII-gated TMO/ECLD routing).
- [ ] Headless CLI runs cleanly without `customtkinter` / `langchain` imports on core path (~30 MB RSS).
- [ ] Exp A–D empirical datasets and tables (JSON + Markdown) generated from real runs.
- [ ] Fresh 6-page IEEE ICETTI 2027 Track C manuscript compiled and verified `<= 6 pages` after experiments complete.

---
*Last updated: 2026-12-13*
