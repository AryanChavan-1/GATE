# GATE — Grounded Architecture for Tiered Edge

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](seaf_agent/)
[![Paper](https://img.shields.io/badge/Paper-IEEE_ICETTI_2027_(Track_C)-00629B.svg)](paper/GATE_ICETTI2027.pdf)

**GATE** (**G**rounded **A**rchitecture for **T**iered **E**dge) is a headless, privacy-invariant multi-tier runtime spanning CPU-only smartphones, x86-64 hosts, and bare-metal inference appliances. It provides deterministic PII containment ahead of external routing, scoped SQLite WAL memory with synchronous Git-versionable Markdown export, big.LITTLE/thermal-aware mobile CPU execution (`-ngl 0`), and a deterministic JSON recovery + schema/AST filter for fallible sub-2B small language models.

> Companion repository for the IEEE ICETTI 2027 (Track C) manuscript: [paper/GATE_ICETTI2027.pdf](paper/GATE_ICETTI2027.pdf).

---

## Core Architecture

1. **Zero-Exposure PII Gateway (`seaf_agent/gateway.py`):** Deterministic regex screening locks PII and Tier 1–2 workloads strictly to `LOCAL_OFFLINE_EDGE` (`SecurityError` on residual entity detection). Sanitized Tier-3 payloads pass downstream to a linear latency-energy cost heuristic ($J = 0.6\hat{L} + 0.4\hat{E}$) wrapped in a `CLOSED/OPEN/HALF_OPEN` circuit breaker (`seaf_agent/sovereign_connector.py`).
2. **Headless Edge Orchestration & Telemetry (`seaf_agent/cli.py`, `orchestrator.py`, `telemetry.py`, `hardware_adapter.py`):** Decoupled from workstation GUI/framework imports (`customtkinter`, `langchain`), with stdlib `/proc/meminfo` + `/proc/self/status` fallback (`24.46–31.54 MB` RSS), `W1.58A8` (`5.0×`) and `INT4` (`4.0×`) quantization scaling, Android `-ngl 0` mobile GPU protection, and a design-ready `npu_safe` RAG configuration (`seaf_agent/rag.py`).
3. **File-First Scoped Memory (`seaf_agent/memory.py`):** SQLite WAL (`frames.db`) with hierarchical dot-notation scopes (`sda.finance.payroll` $\rightarrow$ `sda.finance` $\rightarrow$ `sda.global`, `0` cross-scope leaks) and synchronous Markdown audit export (`procedural_memory_master.md`).
4. **Deterministic Sub-2B Schema & AST Filter (`seaf_agent/tools/filters.py`, `critic.py`):** Strips Markdown fences, extracts balanced-brace JSON, enforces tool allow-lists and exact schema types (rejecting `bool` passed to `int`), and runs AST validation prior to sandbox execution.

---

## Quick Start

### 1. Run Unit & Contract Tests
```bash
python -m pytest seaf_agent/tests -v
```
*(Latest verified run: `18 passed, 1 skipped` — `test_npu_safe_rag_profile` skips when optional local embedder/runtime deps are absent.)*

### 2. Headless Edge CLI (`seaf_agent/cli.py`)
```bash
# Inspect live memory telemetry, RSS, and detected backend
python -m seaf_agent.cli status

# Inspect PII containment and Tier 1-3 routing (dry-run)
python -m seaf_agent.cli route --prompt "Summarize this internal ticket" --tier 3 --dry-run

# Run deterministic JSON recovery + schema gate on raw SLM text
python -m seaf_agent.cli validate-tool \
  --raw '```json {"tool": "read_sensor", "arguments": {"sensor_id": "s1", "samples": 5}} ```' \
  --schemas '{"read_sensor": {"required": ["sensor_id", "samples"], "properties": {"sensor_id": {"type": "string"}, "samples": {"type": "integer"}}}}'

# Run the 3-pillar verification demo
python -m seaf_agent.cli demo
```

### 3. Reproducing Benchmarks (`benchmarks/`)
- `benchmarks/run_exp_a_overhead.py`: Headless gateway latency, RSS, WAL write, and scope-isolation audit (`Exp A`).
- `benchmarks/run_exp_b_thermal.py`: 20-iteration sustained CPU pipeline curve & energy model (`Exp B`).
- `benchmarks/run_exp_c_tool_calling.py`: 100-prompt MCP tool-calling raw vs. GATE recovery benchmark (`Exp C`).
- `benchmarks/run_exp_d_baremetal.py` & `benchmarks/run_exp_d_phone.py`: Host and Android (`adb reverse`) Tier-3 offload to bare-metal `llm.asm` QEMU/KVM (`Exp D`).
- `benchmarks/summarize_results.py`: Aggregates `benchmarks/results/*.json` into [benchmarks/results/SUMMARY_RQ1_RQ4.md](benchmarks/results/SUMMARY_RQ1_RQ4.md).

---

## Key Verified Results (`Exp A–D`)

Full tables live in [benchmarks/results/SUMMARY_RQ1_RQ4.md](benchmarks/results/SUMMARY_RQ1_RQ4.md).

### Exp A — Headless Overhead & Isolation
| Platform | Telemetry | RSS (MB) | Gateway Mean / P99 (ms) | PII Contain | WAL Write (ms) | Scope Query (ms) | Leaks |
|---|---|---:|---:|---:|---:|---:|---:|
| Windows x86-64 | `psutil` | 31.54 | 0.0149 / 0.0563 | 100.00% | 13.2515 | 4.3324 | 0 |
| WSL2 Linux x86-64 | `proc_meminfo` | 24.46 | 0.0116 / 0.0402 | 100.00% | 7.4187 | 1.0379 | 0 |
| Galaxy A27 5G (`SM-A276B`, Android 17) | `proc_meminfo` | 28.15 | **0.0131 / 0.0177** | **100.00%** | 16.2277 | 2.7209 | **0** |

### Exp B & Exp C — Physical Galaxy A27 5G (`-t 4 -ngl 0`, Modeled `5 W`) vs. x86 (`28 W`)
- **big.LITTLE Thread Pinning (`-t 4`):** Pinning to 4 Cortex-A78 performance cores unlocks **39.42 tok/s** (`Qwen2.5-0.5B`, `0.15 MJ/Mtok`) and **15.61 tok/s** (`Qwen2.5-1.5B`, `0.36 MJ/Mtok`), avoiding the `-t 8` efficiency-core barrier stall (`0.52 tok/s` on `1.5B`).
- **ARM64 `bitnet.cpp` `I2_S` Fix:** Patching `quants.c` with an ARM64 NEON DotProd (`vdotq_s32`) kernel and bypassing `ACT_PARALLEL` in `ggml-cpu-i2s.c` restores AVX2 token parity at **10.22 tok/s** (`0.57 MJ/Mtok`, peak `thermal_zone0` `54.8 °C`).
- **100-Prompt Sub-2B MCP Tool Calling:** GATE lifts `Qwen2.5-0.5B` (`0%` x86 / `2%` phone strict raw) and `Qwen2.5-1.5B` (`2%` x86 / `28%` phone strict raw) to **100% (100/100) exact-argument execution** (`1,241.12 ms` and `2,202.06 ms` mean on phone) while rejecting **100/100** malformed `BitNet b1.58 2B4T` calls prior to execution.

### Exp D — Bare-Metal `llm.asm` QEMU/KVM Tier-3 Offload
- `5/5` PII prompts locked locally (`0` leaks at `:8080`) on both WSL2 and Galaxy A27 5G.
- `5/5` WSL2 offloads (`5,056.37 ms` mean E2E) and `3/3` Galaxy A27 5G over USB `adb reverse` offloads (`3,537.65 ms` mean E2E) completed against the 68 KB HTTP/QEMU Multiboot build (`asm-llm-os.elf`, `107.78 tok/s` prefill, `15.17 tok/s` decode, `375.90 ms` boot).

---

## Repository Layout

- `seaf_agent/` — Core GATE runtime modules, adapters, tools, and unit tests (legacy package name preserved for import stability).
- `benchmarks/` — Reproducible Exp A–D scripts, results JSONs, and [SUMMARY_RQ1_RQ4.md](benchmarks/results/SUMMARY_RQ1_RQ4.md).
- `paper/` — IEEE ICETTI 2027 Track C LaTeX source ([GATE_ICETTI2027.tex](paper/GATE_ICETTI2027.tex)), figure generator ([generate_figures.py](paper/generate_figures.py)), BibTeX ([references.bib](paper/references.bib)), and compiled 6-page manuscript ([GATE_ICETTI2027.pdf](paper/GATE_ICETTI2027.pdf)).
- `LICENSE` — Apache License 2.0.

---

## License & Citation

Released under the [Apache License 2.0](LICENSE). Repository: [https://github.com/AryanChavan-1/GATE](https://github.com/AryanChavan-1/GATE).
