"""
Exp C (RQ4): 100-Prompt Sub-2B MCP Tool-Calling Reliability Benchmark.
Compares strict whole-response JSON validity vs SEAF deterministic recovery + schema gate
across Qwen2.5-0.5B, Qwen2.5-1.5B (Ollama), and BitNet b1.58 2B4T (bitnet.cpp).
"""

import argparse
import json
import random
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from seaf_agent.telemetry import telemetry
from seaf_agent.tools.filters import recover_and_validate_tool_call

TOOL_SCHEMAS = {
    "read_sensor": {
        "required": ["sensor_id", "samples"],
        "properties": {"sensor_id": {"type": "string"}, "samples": {"type": "integer"}},
    },
    "query_scope_memory": {
        "required": ["scope", "limit"],
        "properties": {"scope": {"type": "string"}, "limit": {"type": "integer"}},
    },
    "set_throttle_policy": {
        "required": ["ctx_size", "sequential"],
        "properties": {"ctx_size": {"type": "integer"}, "sequential": {"type": "boolean"}},
    },
    "audit_pii_frame": {
        "required": ["frame_id", "strict"],
        "properties": {"frame_id": {"type": "string"}, "strict": {"type": "boolean"}},
    },
    "dispatch_edge_task": {
        "required": ["target", "tier"],
        "properties": {"target": {"type": "string"}, "tier": {"type": "integer"}},
    },
}


def generate_prompts(seed: int = 42, per_tool: int = 20):
    rng = random.Random(seed)
    scenarios = {
        "read_sensor": lambda i: {"sensor_id": f"temp_node_{rng.randint(1, 50)}", "samples": rng.randint(1, 20)},
        "query_scope_memory": lambda i: {"scope": rng.choice(["sda.finance", "sda.coding", "sda.global"]), "limit": rng.randint(1, 10)},
        "set_throttle_policy": lambda i: {"ctx_size": rng.choice([1024, 2048, 4096]), "sequential": rng.choice([True, False])},
        "audit_pii_frame": lambda i: {"frame_id": f"frm_{1000 + i}", "strict": True},
        "dispatch_edge_task": lambda i: {"target": rng.choice(["local_bitnet", "bare_metal"]), "tier": rng.choice([1, 2, 3])},
    }
    prompts = []
    for tool_name, gen_args in scenarios.items():
        schema = TOOL_SCHEMAS[tool_name]
        for i in range(per_tool):
            args = gen_args(i)
            prompt = (
                "Return ONLY a single JSON object matching this tool call format: "
                '{"tool": "<name>", "arguments": {...}}. '
                f"Call tool '{tool_name}' with schema {json.dumps(schema)} and exact arguments {json.dumps(args)}."
            )
            prompts.append({"expected_tool": tool_name, "expected_args": args, "prompt": prompt})
    rng.shuffle(prompts)
    return prompts


def query_ollama(model: str, prompt: str, base_url: str, timeout_s: float = 60.0) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": 128, "num_gpu": 0},
    }
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8")).get("response", "")


def query_bitnet(cli_path: str, model_path: str, prompt: str, threads: int = 8) -> str:
    cmd = [
        cli_path,
        "-m", model_path,
        "-p", prompt,
        "-t", str(threads),
        "-c", "1024",
        "-n", "128",
        "-ngl", "0",
        "--temp", "0",
        "--no-display-prompt",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120.0)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[:200])
    return res.stdout


def query_bitnet_server(server_url: str, prompt: str, timeout_s: float = 120.0, template_mode: str = "bitnet_human") -> str:
    base = server_url.rstrip("/")
    if template_mode == "bitnet_human":
        payload = {
            "prompt": f"<|begin_of_text|>Human: {prompt}\n\nBITNETAssistant: ",
            "n_predict": 96,
            "temperature": 0.0,
            "stop": ["<|end_of_text|>", "<|eot_id|>", "Human:"],
        }
        req = urllib.request.Request(
            f"{base}/completion",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("content", "")

    payload = {
        "model": "bitnet-b1.58-2b4t",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 96,
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        f"{base}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("choices", [{}])[0].get("message", {}).get("content", "")


def evaluate_model(label: str, runner_fn, prompts: list) -> dict:
    strict_pass = 0
    recovered_pass = 0
    exact_arg_pass = 0
    errors = {}
    latencies_ms = []

    for idx, item in enumerate(prompts):
        t0 = time.perf_counter()
        try:
            raw = runner_fn(item["prompt"])
        except Exception as exc:
            raw = f"ERROR: {exc}"
        lat_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(lat_ms)

        gate = recover_and_validate_tool_call(raw, TOOL_SCHEMAS)
        if gate["strict_raw_valid"]:
            strict_pass += 1
        if gate["valid"]:
            recovered_pass += 1
            if gate["tool"] == item["expected_tool"] and gate["arguments"] == item["expected_args"]:
                exact_arg_pass += 1
        else:
            cat = gate["error_category"] or "unknown"
            errors[cat] = errors.get(cat, 0) + 1

        if (idx + 1) % 20 == 0:
            print(f"[{label}] {idx + 1}/{len(prompts)} | strict={strict_pass} recovered={recovered_pass}", flush=True)

    s_lat = sorted(latencies_ms)
    n = len(prompts)
    return {
        "model": label,
        "total_prompts": n,
        "strict_raw_pass": strict_pass,
        "strict_raw_pct": round((strict_pass / n) * 100.0, 2),
        "seaf_recovered_pass": recovered_pass,
        "seaf_recovered_pct": round((recovered_pass / n) * 100.0, 2),
        "exact_arg_match": exact_arg_pass,
        "exact_arg_pct": round((exact_arg_pass / n) * 100.0, 2),
        "failure_breakdown": errors,
        "mean_latency_ms": round(sum(latencies_ms) / n, 2),
        "p95_latency_ms": round(s_lat[min(n - 1, int(0.95 * n))], 2),
        "rss_mb": telemetry.sample()["process_rss_mb"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--per-tool", type=int, default=20)
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--ollama-models", nargs="*", default=["qwen2.5:0.5b", "qwen2.5:1.5b"])
    ap.add_argument("--bitnet-cli", default="")
    ap.add_argument("--bitnet-model", default="")
    ap.add_argument("--bitnet-server-url", default="")
    ap.add_argument("--server-models", nargs="*", default=[], help="label|url[|template_mode]")
    ap.add_argument("--bitnet-threads", type=int, default=8)
    ap.add_argument("--host-tag", default="pc_cpu")
    ap.add_argument("--out-dir", default=str(ROOT / "benchmarks" / "results"))
    ap.add_argument("--merge", action="store_true", help="Merge results by model label into existing output JSON")
    args = ap.parse_args()

    prompts = generate_prompts(seed=args.seed, per_tool=args.per_tool)
    results = []
    for m in args.ollama_models:
        results.append(evaluate_model(m, lambda p, model=m: query_ollama(model, p, args.ollama_url), prompts))

    for spec in args.server_models:
        parts = [p.strip() for p in spec.split("|")]
        label = parts[0]
        url = parts[1]
        mode = parts[2] if len(parts) > 2 and parts[2] else "chat"
        results.append(
            evaluate_model(
                label,
                lambda p, u=url, md=mode: query_bitnet_server(u, p, template_mode=md),
                prompts,
            )
        )

    if args.bitnet_server_url:
        results.append(
            evaluate_model(
                "bitnet-b1.58-2b4t",
                lambda p: query_bitnet_server(args.bitnet_server_url, p),
                prompts,
            )
        )
    elif args.bitnet_cli and args.bitnet_model:
        results.append(
            evaluate_model(
                "bitnet-b1.58-2b4t",
                lambda p: query_bitnet(args.bitnet_cli, args.bitnet_model, p, threads=args.bitnet_threads),
                prompts,
            )
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"exp_c_{args.host_tag}.json"
    if args.merge and out_file.exists():
        existing = json.loads(out_file.read_text(encoding="utf-8")).get("results", [])
        new_labels = {r["model"] for r in results}
        results = [r for r in existing if r.get("model") not in new_labels] + results
    payload = {"experiment": "ExpC_Sub2B_ToolCalling", "seed": args.seed, "results": results}
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[Exp C] Saved {out_file}")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
