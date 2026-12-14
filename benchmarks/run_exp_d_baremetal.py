"""
Exp D: Distributed SEAF Gateway -> Bare-Metal llm.asm Appliance Collaborative Offload Benchmark.
Starts the HTTP :8080 bridge backed by live QEMU/KVM asm-llm-os.elf (in WSL2),
runs 5 PII-locked requests + 5 sanitized Tier-3 offload requests through SEAFHybridGateway,
and compares bare-metal QEMU/KVM decode speed against Linux ELF asm-llm.
"""

import argparse
import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.bare_metal_bridge import run_llm_asm_kvm
from seaf_agent.gateway import SEAFHybridGateway


def benchmark_linux_asm_llm(repo_dir: str, prompt: str, max_tokens: int = 48, threads: int = 8) -> dict:
    """Measure Linux user-space static ELF (asm-llm) on the same prompt."""
    cmd = [
        f"{repo_dir}/build/asm-llm",
        "-m", f"{repo_dir}/models/qwen3-0.6b-q8_0.asmbin",
        "-p", prompt,
        "-n", str(max_tokens),
        "-t", str(threads),
    ]
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60.0)
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": res.returncode == 0,
        "wall_ms": wall_ms,
        "output": (res.stdout or "")[-400:],
        "stderr": (res.stderr or "")[-400:],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-dir", default="/root/seaf-edge/llm.asm")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--smp", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=32)
    ap.add_argument("--out-dir", default=str(ROOT / "benchmarks" / "results"))
    args = ap.parse_args()

    received_requests = []

    class _TrackedHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            msgs = body.get("messages", [])
            user_prompt = next((m["content"] for m in reversed(msgs) if m.get("role") == "user"), "Hello")
            received_requests.append(user_prompt)
            bm = run_llm_asm_kvm(args.repo_dir, user_prompt, max_tokens=args.max_tokens, smp=args.smp)
            resp = {
                "id": "llm-asm-baremetal",
                "object": "chat.completion",
                "model": "qwen3-0.6b-q8_0",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": bm["raw_output"]}, "finish_reason": "stop"}],
                "metrics": bm,
            }
            encoded = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", args.port), _TrackedHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    import seaf_agent.gateway as gw_mod
    gw_mod.BAREMETAL_APPLIANCE_URL = f"http://127.0.0.1:{args.port}/v1/chat/completions"
    gw = SEAFHybridGateway(request_timeout_s=60.0)
    gw_mod.sovereign_connector.request_timeout_s = 60.0

    pii_prompts = [
        "Audit Jane Doe SSN 123-45-6789 salary $145,000",
        "Check patient medical_record 9921 for john@corp.org",
        "Verify card 4111-2222-3333-4444 on payroll host",
        "Review secret tax_id 88-1234567 for hr@firm.com",
        "Inspect phone 415-555-0199 confidential audit",
    ]
    tier3_prompts = [
        "Explain why deterministic PII filtering protects distributed 5G edge nodes in two sentences.",
        "Summarize how 1.58-bit ternary weights reduce CPU memory bandwidth in two sentences.",
        "Describe why bare-metal inference reduces OS scheduling jitter in two sentences.",
        "List two benefits of SQLite WAL mode for edge agent memory governance.",
        "Explain how schema validation prevents malformed tool calls from sub-2B models.",
    ]

    try:
        pii_results = []
        for p in pii_prompts:
            r = gw.route_request(p, task_complexity_tier=3)
            pii_results.append({"destination": r["destination"], "entities": r["inspection"]["detected_entities"]})

        offload_results = []
        for idx, p in enumerate(tier3_prompts):
            t0 = time.perf_counter()
            r = gw.execute_routed_request(p, task_complexity_tier=3, tier3_target="bare_metal")
            e2e_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            offload_results.append({
                "idx": idx + 1,
                "destination": r["destination"],
                "backend": r["execution"].get("backend"),
                "status": r["execution"].get("status"),
                "e2e_ms": e2e_ms,
                "baremetal_wall_ms": r["execution"].get("elapsed_ms"),
            })
            print(f"[Exp D] Offload {idx+1}/5 -> {r['destination']} ({r['execution'].get('backend')}) e2e={e2e_ms}ms", flush=True)

        linux_elf = benchmark_linux_asm_llm(args.repo_dir, tier3_prompts[0], max_tokens=args.max_tokens, threads=args.smp)
    finally:
        server.shutdown()
        server.server_close()

    # Verify zero raw PII ever arrived at the bare-metal HTTP appliance
    leaks = sum(1 for req_txt in received_requests if gw.inspect_payload(req_txt)["has_pii"])
    e2e_list = [x["e2e_ms"] for x in offload_results]

    report = {
        "experiment": "ExpD_Collaborative_BareMetal_Offload",
        "pii_requests_tested": len(pii_prompts),
        "pii_local_locked_count": sum(1 for x in pii_results if x["destination"] == "LOCAL_OFFLINE_EDGE"),
        "pii_leaks_observed_at_appliance": leaks,
        "tier3_offloads": offload_results,
        "mean_e2e_baremetal_ms": round(sum(e2e_list) / len(e2e_list), 2),
        "linux_static_elf_asm_llm": linux_elf,
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "exp_d_baremetal_kvm.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[Exp D] Saved {out_file}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
