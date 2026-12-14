"""Aggregate all Exp A-D JSON result files into a single RQ1-RQ4 Markdown summary."""
import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def load_if_exists(name: str):
    p = RESULTS_DIR / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main():
    lines = ["# SEAF-SDA True-Edge Benchmark Summary (RQ1–RQ4)", ""]

    # Exp A
    exp_a_files = [
        "exp_a_windows_x86_64.json",
        "exp_a_wsl2_linux_x86_64.json",
        "exp_a_arm64_qemu_termux_sim.json",
        "exp_a_galaxy_a27_5g.json",
    ]
    lines += [
        "## Exp A: Headless SEAF Overhead & Memory Isolation (RQ1–RQ3)",
        "",
        "| Host / Platform | Telemetry | RSS (MB) | Gateway Mean / P99 (ms) | PII Contain (%) | WAL Write (ms) | Scope Query (ms) | Leakage |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for fn in exp_a_files:
        d = load_if_exists(fn)
        if not d:
            continue
        t = d["telemetry_after"]
        gw = d["gateway_1000"]
        mem = d["memory_engine"]
        lines.append(
            f"| `{d['host_tag']}` ({d['arch']}) | `{t['telemetry_source']}` | {t['process_rss_mb']} | "
            f"{gw['mean_ms']} / {gw['p99_ms']} | {gw['pii_containment_pct']:.2f}% | "
            f"{mem['write_mean_ms_500']} | {mem['query_mean_ms_100']} | {mem['cross_scope_leakage_count']} |"
        )
    lines.append("")

    # Exp B
    lines += [
        "## Exp B: 20-Iteration Sustained CPU Pipeline Stability & Energy (RQ1 / RQ4)",
        "",
        "| Model | Quant | Mean Decode (tok/s) | Mean TTFT (ms) | P95 Pipeline (ms) | Degradation (%) | Est. Energy (MJ/Mtok) | RSS (MB) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for fn in ["exp_b_windows_cpu_ollama.json", "exp_b_wsl2_bitnet.json", "exp_b_galaxy_a27_5g.json"]:
        d = load_if_exists(fn)
        if not d:
            continue
        host = d.get("host_tag", fn)
        for c in d["curves"]:
            lines.append(
                f"| `{c['model']}` ({host}) | `{c['quant_profile']}` | {c['mean_decode_tps']} | "
                f"{c['mean_ttft_ms']} | {c['p95_pipeline_ms']} | {c['throughput_degradation_pct']}% | "
                f"{c['est_energy_mj_per_mtok']} | {c['rss_mb']} |"
            )
    lines.append("")

    # Exp C
    lines += [
        "## Exp C: 100-Prompt Sub-2B MCP Tool-Calling Gate (RQ4)",
        "",
        "| Model | Strict Raw Pass (%) | SEAF Recovered + Schema Pass (%) | Exact Args (%) | Mean / P95 Lat (ms) | Failure Breakdown |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for fn in ["exp_c_windows_cpu_ollama.json", "exp_c_wsl2_bitnet.json", "exp_c_galaxy_a27_5g.json"]:
        d = load_if_exists(fn)
        if not d:
            continue
        host = d.get("host_tag", fn)
        for r in d["results"]:
            fb = json.dumps(r["failure_breakdown"]) if r["failure_breakdown"] else "{}"
            lines.append(
                f"| `{r['model']}` ({host}) | {r['strict_raw_pct']}% ({r['strict_raw_pass']}/{r['total_prompts']}) | "
                f"{r['seaf_recovered_pct']}% ({r['seaf_recovered_pass']}/{r['total_prompts']}) | "
                f"{r['exact_arg_pct']}% | {r['mean_latency_ms']} / {r['p95_latency_ms']} | `{fb}` |"
            )
    lines.append("")

    # Exp D
    for fn, title in [
        ("exp_d_baremetal_kvm.json", "WSL2 Host -> Bare-Metal `asm-llm-os.elf` QEMU/KVM"),
        ("exp_d_galaxy_a27_5g.json", "Galaxy A27 5G (`SM-A276B`) -> USB ADB Reverse -> Bare-Metal `asm-llm-os.elf`"),
    ]:
        exp_d = load_if_exists(fn)
        if not exp_d:
            continue
        tested = exp_d.get("pii_requests_tested", exp_d.get("pii_tested", 0))
        locked = exp_d.get("pii_local_locked_count", exp_d.get("pii_local_locked", 0))
        leaks = exp_d.get("pii_leaks_observed_at_appliance", 0)
        offloads = exp_d.get("tier3_offloads", exp_d.get("offloads", []))
        ok_count = sum(1 for o in offloads if o.get("status") == "SUCCESS")
        mean_e2e = exp_d.get("mean_e2e_baremetal_ms")
        if mean_e2e is None and offloads:
            mean_e2e = round(sum(o.get("e2e_ms", 0.0) for o in offloads) / len(offloads), 2)
        lines += [
            f"## Exp D ({title}): Bare-Metal `llm.asm` Offload & Zero-Leakage Audit (RQ1–RQ2)",
            "",
            f"- **PII Requests Tested:** {tested} | **Local Locked:** {locked} | **Leaks at Appliance `:8080`:** {leaks}",
            f"- **Sanitized Tier-3 Offloads to `asm-llm-os.elf`:** {ok_count}/{len(offloads)} `SUCCESS` | **Mean E2E Cold-Boot+Inference:** {mean_e2e} ms",
        ]
        if "linux_static_elf_asm_llm" in exp_d:
            lines.append(f"- **49 KB Linux Static ELF `asm-llm`:** {exp_d['linux_static_elf_asm_llm']['wall_ms']} ms wall")
        lines.append("")

    out = RESULTS_DIR / "SUMMARY_RQ1_RQ4.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
