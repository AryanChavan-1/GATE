---
milestone: ICETTI-2027-Track-C
version: 0.2.0
updated: 2026-12-13T17:08:00+05:30
---

# Roadmap

> **Current Phase:** 3 - Testbed Provisioning & Experiments (Exp A–D)
> **Status:** executing

## Must-Haves (from SPEC)

- [x] Commit baseline edits in `D:\New folder (2)` (`4607c17`) and clone `AryanChavan-1/SDA` into `D:\Research paper`
- [x] Verify baseline Python environment & unit tests in `D:\Research paper` (`12/12 pytest`, `SEAF/verify_phase2.py`)
- [x] Upgrade `seaf_agent/` for true-edge (headless CLI, `/proc/meminfo`, 1.58-bit, NPU/ARM64, `bitnet.cpp`/`llm.asm`, JSON tool-calling gate, TMO/ECLD routing, NPU-safe RAG)
- [ ] Build from-scratch testbeds (WSL2 KVM `llm.asm`, `bitnet.cpp`, Galaxy A27/Termux protocol) and execute Exp A–D
- [ ] Draft fresh 6-page IEEE ICETTI 2027 Track C paper strictly from verified experimental results

---

## Phases

### Phase 1: Workspace Baseline & Test Harness
**Status:** ✅ Complete
**Objective:** Lock GSD spec/roadmap, verify Python dependencies & existing unit/benchmark suites in `D:\Research paper`, and create a feature branch for Track C upgrades.
**Requirements:** Baseline reproducibility

**Plans:**
- [x] Plan 1.1: Commit `D:\New folder (2)` edits, clone `SDA` into `D:\Research paper`, initialize `.gsd/`
- [x] Plan 1.2: Verify Python venv / `pytest` / `verify_phase2.py` baseline (`12/12` passed on `feat/icetti-2027-true-edge`)

---

### Phase 2: True-Edge Core Codebase Upgrades (`seaf_agent/`)
**Status:** ✅ Complete
**Objective:** Implement Section 4 upgrades across `telemetry.py`, `sycl_adapter.py`/`hardware_adapter.py`, `orchestrator.py`, `sovereign_connector.py`, `tools/filters.py`, `gateway.py`, `rag.py`, and headless CLI entrypoint using Ponytail minimalism.
**Depends on:** Phase 1

**Plans:**
- [x] Plan 2.1: Headless telemetry (`/proc/meminfo`), shared hardware/quantization mappings (`W1.58A8`, ARM64, NPU, Android `-ngl 0`), and `orchestrator.py` scaling
- [x] Plan 2.2: `BitNetBackend` (`bitnet.cpp`) + `BareMetalApplianceBackend` (`llm.asm :8080` / `ModelOS :8000`) + headless CLI entrypoint
- [x] Plan 2.3: Deterministic sub-2B JSON tool-calling recovery/schema gate (`tools/filters.py`, `critic.py`), TMO/ECLD privacy-gated routing (`gateway.py`), and NPU-safe RAG (`rag.py`)

---

### Phase 3: Testbed Provisioning & Experiments (Exp A–D)
**Status:** 🔄 In Progress
**Objective:** Provision `bitnet.cpp` and `llm.asm` in WSL2 (`Ubuntu-24.04` + QEMU/KVM) and prepare the Samsung Galaxy A27 Termux kit from scratch, then execute Exp A–D and export RQ1–RQ4 tables.
**Depends on:** Phase 2

**Plans:**
- [ ] Plan 3.1: Provision WSL2 `bitnet.cpp` + QEMU/KVM `llm.asm` bare-metal appliance & run Exp D / PC CPU Exp C
- [ ] Plan 3.2: Prepare Galaxy A27 Termux bundle & run Exp A, Exp B (20-iter thermal), Exp C (100-prompt tool-calling), and Exp D (Wi-Fi offload)

---

### Phase 4: Fresh 6-Page IEEE ICETTI 2027 Track C Paper
**Status:** ⬜ Not Started
**Objective:** After all experiments and benchmarks are complete, write and compile a fresh 6-page IEEE conference paper (`Track C`) using the official `icetti.siesgst.edu.in` template.
**Depends on:** Phase 3

**Plans:**
- [ ] Plan 4.1: Fetch official IEEE template, populate Sections I–VI with verified RQ1–RQ4 tables/plots and 15–20 BibTeX citations, verify `<= 6` pages
