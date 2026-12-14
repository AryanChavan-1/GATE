"""Exp D Phone Runner: Galaxy A27 (Termux ARM64) -> ADB :8080 -> WSL2 QEMU/KVM llm.asm."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import seaf_agent.sovereign_connector as sc
from seaf_agent.gateway import SEAFHybridGateway


def main():
    sc.sovereign_connector.request_timeout_s = 60.0
    gw = SEAFHybridGateway(request_timeout_s=60.0)

    pii_prompts = [
        "Audit Jane Doe SSN 123-45-6789 salary $145,000",
        "Check patient medical_record 9921 for john@corp.org",
        "Verify card 4111-2222-3333-4444 on payroll host",
        "Review secret tax_id 88-1234567 for hr@firm.com",
        "Inspect phone 415-555-0199 confidential audit",
    ]
    pii_locked = sum(
        1 for p in pii_prompts if gw.route_request(p, task_complexity_tier=3)["destination"] == "LOCAL_OFFLINE_EDGE"
    )

    tier3_prompts = [
        "Explain why deterministic PII filtering protects 5G edge nodes in two sentences.",
        "Summarize how 1.58-bit ternary weights reduce mobile CPU bandwidth in two sentences.",
        "Describe why bare-metal inference reduces OS jitter in two sentences.",
    ]
    offloads = []
    for idx, p in enumerate(tier3_prompts):
        t0 = time.perf_counter()
        res = gw.execute_routed_request(p, task_complexity_tier=3, tier3_target="bare_metal")
        offloads.append({
            "idx": idx + 1,
            "destination": res["destination"],
            "backend": res["execution"].get("backend"),
            "status": res["execution"].get("status"),
            "e2e_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "reply_preview": (res["execution"].get("text") or "")[-200:],
        })

    out = {
        "experiment": "ExpD_Phone_GalaxyA27_To_BareMetal_KVM",
        "device": "SM-A276B",
        "pii_tested": len(pii_prompts),
        "pii_local_locked": pii_locked,
        "offloads": offloads,
    }
    out_dir = ROOT / "benchmarks" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "exp_d_galaxy_a27_5g.json"
    out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
