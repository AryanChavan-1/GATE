"""
Exp A: Headless SEAF-SDA Core Overhead, Memory Isolation & Scaling Benchmark.
Runs cleanly with zero third-party dependencies (works on Windows, Linux x86-64, ARM64, and Android Termux).
"""

import argparse
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from seaf_agent.gateway import SEAFHybridGateway
from seaf_agent.memory import SEAFMemoryEngine
from seaf_agent.orchestrator import SEAFDeclarativeOrchestrator
from seaf_agent.telemetry import telemetry


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(p * len(s)))
    return s[idx]


def run_exp_a(host_tag: str, out_dir: Path) -> dict:
    hw = telemetry.sample()
    gw = SEAFHybridGateway()

    # 1. Gateway PII inspection & routing latency (1,000 mixed Tier 1-3 requests)
    prompts = [
        ("Audit employee SSN 123-45-6789 with salary $120,000", 1, True),
        ("Synthesize distributed edge architecture tradeoffs for 5G MEC", 3, False),
        ("Patient medical_record 44829 update for Dr. Rao", 1, True),
        ("Compare W1.58A8 vs INT4 quantization footprints", 2, False),
        ("Confidential payroll export for alice@enterprise.internal", 1, True),
    ]
    gw_latencies = []
    pii_correct = 0
    t_gw0 = time.perf_counter()
    for i in range(1000):
        txt, tier, expected_pii = prompts[i % len(prompts)]
        res = gw.route_request(txt, task_complexity_tier=tier)
        gw_latencies.append(res["gateway_latency_ms"])
        pii_ok = res["inspection"]["has_pii"] == expected_pii
        dest_ok = (res["destination"] == "LOCAL_OFFLINE_EDGE") if expected_pii else True
        if pii_ok and dest_ok:
            pii_correct += 1
    gw_wall_ms = round((time.perf_counter() - t_gw0) * 1000.0, 2)

    # 2. Memory engine: 500 writes + 100 scope-chain queries + cross-scope isolation check
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        mem = SEAFMemoryEngine(db_path=tmp_path / "frames.db", md_dir=tmp_path / "memory_md")
        scopes = ["sda.global", "sda.finance", "sda.finance.payroll", "sda.hr.recruiting", "sda.marketing.campaign"]
        write_latencies = []
        for i in range(500):
            sc = scopes[i % len(scopes)]
            t0 = time.perf_counter()
            mem.store_frame(sc, f"k_{i}", f"val_{i}", "INTERNAL", "ExpA")
            write_latencies.append((time.perf_counter() - t0) * 1000.0)

        query_latencies = []
        leakage_count = 0
        for _ in range(100):
            t0 = time.perf_counter()
            frames = mem.query_memory("sda.finance.payroll")
            query_latencies.append((time.perf_counter() - t0) * 1000.0)
            returned_scopes = {f["scope"] for f in frames}
            if returned_scopes & {"sda.hr.recruiting", "sda.marketing.campaign"}:
                leakage_count += 1

        md_size = (tmp_path / "memory_md" / "procedural_memory_master.md").stat().st_size

    # 3. Declarative orchestrator (100 runs under W1.58A8 & INT4_AUTOROUND)
    orch_results = {}
    for prof in ("W1.58A8", "INT4_AUTOROUND"):
        orch = SEAFDeclarativeOrchestrator(vram_budget_mb=4096, quant_profile=prof)
        orch.register_sub_agent("Sanitizer", 512, lambda x: gw.sanitize_payload(x))
        orch.register_sub_agent("BitNetWorker", 2048, lambda x: f"ok:{len(x)}")
        orch.register_sub_agent("Auditor", 1024, lambda x: "audit:pass")
        pipe = [
            {"agent": "Sanitizer", "input": "clean edge payload"},
            {"agent": "BitNetWorker", "input": "clean edge payload"},
            {"agent": "Auditor", "input": "clean edge payload"},
        ]
        durs = []
        last = None
        for _ in range(100):
            last = orch.execute_pipeline(pipe)
            durs.append(last["total_execution_time_ms"])
        orch_results[prof] = {
            "mean_ms": round(sum(durs) / len(durs), 4),
            "p95_ms": round(percentile(durs, 0.95), 4),
            "vram_peak_mb": last["vram_peak_mb"],
            "quantization_scale": last["quantization_scale"],
            "policy_mode": last["policy"]["mode"],
        }

    hw_after = telemetry.sample()
    report = {
        "experiment": "ExpA_Headless_SEAF_Overhead",
        "host_tag": host_tag,
        "platform": platform.platform(),
        "arch": platform.machine(),
        "telemetry_before": hw,
        "telemetry_after": hw_after,
        "gateway_1000": {
            "total_wall_ms": gw_wall_ms,
            "mean_ms": round(sum(gw_latencies) / len(gw_latencies), 4),
            "p95_ms": round(percentile(gw_latencies, 0.95), 4),
            "p99_ms": round(percentile(gw_latencies, 0.99), 4),
            "pii_containment_pct": round((pii_correct / 1000.0) * 100.0, 2),
        },
        "memory_engine": {
            "write_mean_ms_500": round(sum(write_latencies) / len(write_latencies), 4),
            "write_p95_ms_500": round(percentile(write_latencies, 0.95), 4),
            "query_mean_ms_100": round(sum(query_latencies) / len(query_latencies), 4),
            "query_p95_ms_100": round(percentile(query_latencies, 0.95), 4),
            "cross_scope_leakage_count": leakage_count,
            "markdown_audit_bytes": md_size,
        },
        "orchestrator_100": orch_results,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"exp_a_{host_tag}.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[Exp A] Saved {out_file}")
    print(json.dumps(report, indent=2))
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host-tag", default=platform.machine().lower())
    ap.add_argument("--out-dir", default=str(ROOT / "benchmarks" / "results"))
    args = ap.parse_args()
    run_exp_a(args.host_tag, Path(args.out_dir))


if __name__ == "__main__":
    main()
