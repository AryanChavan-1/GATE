# SEAF-SDA True-Edge Benchmark Summary (RQ1–RQ4)

## Exp A: Headless SEAF Overhead & Memory Isolation (RQ1–RQ3)

| Host / Platform | Telemetry | RSS (MB) | Gateway Mean / P99 (ms) | PII Contain (%) | WAL Write (ms) | Scope Query (ms) | Leakage |
|---|---|---:|---:|---:|---:|---:|---:|
| `windows_x86_64` (AMD64) | `psutil` | 31.54 | 0.0149 / 0.0563 | 100.00% | 13.2515 | 4.3324 | 0 |
| `wsl2_linux_x86_64` (x86_64) | `proc_meminfo` | 24.46 | 0.0116 / 0.0402 | 100.00% | 7.4187 | 1.0379 | 0 |
| `arm64_qemu_termux_sim` (aarch64) | `proc_meminfo` | 49.64 | 0.3071 / 1.2891 | 100.00% | 60.2348 | 46.6227 | 0 |

## Exp B: 20-Iteration Sustained CPU Pipeline Stability & Energy (RQ1 / RQ4)

| Model | Quant | Mean Decode (tok/s) | Mean TTFT (ms) | P95 Pipeline (ms) | Degradation (%) | Est. Energy (MJ/Mtok) | RSS (MB) |
|---|---|---:|---:|---:|---:|---:|---:|
| `qwen2.5:0.5b-cpu` | `INT4_AUTOROUND` | 21.57 | 278.67 | 3473.37 | 29.5% | 1.59 | 33.82 |
| `qwen2.5:1.5b-cpu` | `INT4_AUTOROUND` | 8.66 | 502.81 | 9160.24 | -19.53% | 3.6 | 33.77 |
| `bitnet-b1.58-2b4t` | `W1.58A8` | 10.36 | 485.38 | 21063.94 | -26.28% | 3.17 | 25.5 |

## Exp C: 100-Prompt Sub-2B MCP Tool-Calling Gate (RQ4)

| Model | Strict Raw Pass (%) | SEAF Recovered + Schema Pass (%) | Exact Args (%) | Mean / P95 Lat (ms) | Failure Breakdown |
|---|---:|---:|---:|---:|---|
| `qwen2.5:0.5b` | 0.0% (0/100) | 100.0% (100/100) | 100.0% | 1548.17 / 1857.86 | `{}` |
| `qwen2.5:1.5b` | 2.0% (2/100) | 100.0% (100/100) | 100.0% | 3387.74 / 4138.03 | `{}` |
| `bitnet-b1.58-2b4t` | 0.0% (0/100) | 0.0% (0/100) | 0.0% | 9094.3 / 10507.2 | `{"json_recovery_error": 58, "unknown_tool": 37, "type_mismatch": 5}` |

## Exp D: Bare-Metal `llm.asm` QEMU/KVM Offload & Zero-Leakage Audit (RQ1–RQ2)

- **PII Requests Tested:** 5 | **Local Locked:** 5 | **Leaks at Appliance `:8080`:** 0
- **Sanitized Tier-3 Offloads to `asm-llm-os.elf`:** 5/5 `SUCCESS` | **Mean E2E Cold-Boot+Inference:** 5056.37 ms
- **49 KB Linux Static ELF `asm-llm`:** 2831.92 ms wall
