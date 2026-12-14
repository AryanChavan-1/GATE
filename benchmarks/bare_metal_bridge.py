"""
Exp D Bare-Metal Appliance HTTP Bridge (:8080) & Benchmark Runner.
Exposes an OpenAI-compatible /v1/chat/completions endpoint backed by llm.asm
(QEMU/KVM bare-metal asm-llm-os.elf or Linux ELF asm-llm) so seaf_agent.gateway
can execute real end-to-end Tier-3 bare-metal offloads.
"""

import argparse
import json
import re
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PREFILL_RE = re.compile(r"prefill:\s*(\d+)\s*tok in\s*([0-9.]+)\s*ms\s*\(([0-9.]+)\s*tok/s\)")
DECODE_RE = re.compile(r"decode\s*:\s*(\d+)\s*tok in\s*([0-9.]+)\s*ms\s*\(([0-9.]+)\s*tok/s")


def run_llm_asm_kvm(repo_dir: str, prompt: str, max_tokens: int = 48, smp: int = 8) -> dict:
    """Boot llm.asm bare-metal Multiboot kernel under QEMU/KVM for one prompt."""
    t0 = time.perf_counter()
    safe_prompt = prompt.replace('"', "'").replace("\n", " ")[:240]
    cmd = [
        "python3",
        f"{repo_dir}/scripts/test_qemu_boot.py",
        "gen",
        "--accel", "kvm",
        "--kernel", f"{repo_dir}/build/asm-llm-os.elf",
        "--model", f"{repo_dir}/models/qwen3-0.6b-q8_0.asmbin",
        "--ram", "2G",
        "--smp", str(smp),
        "--max-tokens", str(max_tokens),
        "--prompt", safe_prompt,
    ]
    res = subprocess.run(cmd, cwd=repo_dir, capture_output=True, text=True, timeout=60.0)
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    out = res.stdout or ""
    pf = PREFILL_RE.search(out)
    dc = DECODE_RE.search(out)
    return {
        "ok": res.returncode == 0,
        "wall_ms": wall_ms,
        "prefill_tps": float(pf.group(3)) if pf else 0.0,
        "decode_tps": float(dc.group(3)) if dc else 0.0,
        "raw_output": out.strip()[-600:],
    }


def serve_bridge(repo_dir: str, host: str = "0.0.0.0", port: int = 8080, smp: int = 8):
    class _BridgeHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            msgs = body.get("messages", [])
            user_prompt = next((m["content"] for m in reversed(msgs) if m.get("role") == "user"), "Hello")
            max_tok = int(body.get("max_tokens", 48))
            bm = run_llm_asm_kvm(repo_dir, user_prompt, max_tokens=max_tok, smp=smp)
            resp = {
                "id": "llm-asm-baremetal",
                "object": "chat.completion",
                "model": body.get("model", "qwen3-0.6b-q8_0"),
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

    server = HTTPServer((host, port), _BridgeHandler)
    print(f"[llm.asm Bridge] Serving OpenAI-compatible :8080 -> QEMU/KVM ({repo_dir})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-dir", default="/root/seaf-edge/llm.asm")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--smp", type=int, default=8)
    args = ap.parse_args()
    serve_bridge(args.repo_dir, args.host, args.port, args.smp)
