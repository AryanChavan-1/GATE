"""
Exp B: Sustained 20-Iteration CPU Thermal, Tail Latency & Energy Stability Benchmark.
Executes 20 consecutive warm iterations of a 3-agent SEAF pipeline:
  Sanitizer -> EdgeSLMReasoner (BitNet b1.58 2B4T vs Qwen2.5-1.5B CPU-only) -> ScopeMemoryAudit
Logs TTFT/prompt eval, decode tok/s, total latency, P95, degradation curve, and MJ/Mtok.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from seaf_agent.gateway import SEAFHybridGateway
from seaf_agent.memory import SEAFMemoryEngine
from seaf_agent.orchestrator import SEAFDeclarativeOrchestrator
from seaf_agent.telemetry import telemetry

BITNET_TIMING_RE = re.compile(
    r"eval time\s*=\s*([0-9.]+)\s*ms\s*/\s*(\d+)\s*runs.*?([0-9.]+)\s*tokens per second",
    re.IGNORECASE,
)


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(p * len(s)))]


def run_ollama_cpu_step(model: str, prompt: str, base_url: str, n_predict: int = 64) -> dict:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": n_predict, "num_gpu": 0},
    }
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    prompt_eval_ms = data.get("prompt_eval_duration", 0) / 1e6
    eval_ms = data.get("eval_duration", 0) / 1e6
    eval_cnt = max(1, int(data.get("eval_count", n_predict)))
    tps = (eval_cnt / (eval_ms / 1000.0)) if eval_ms > 0 else 0.0
    return {
        "text": data.get("response", ""),
        "ttft_ms": round(prompt_eval_ms, 2),
        "decode_tps": round(tps, 2),
        "tokens": eval_cnt,
        "wall_ms": round(wall_ms, 2),
    }


def run_bitnet_cpu_step(cli_path: str, model_path: str, prompt: str, threads: int = 8, n_predict: int = 64) -> dict:
    cmd = [
        cli_path,
        "-m", model_path,
        "-p", prompt,
        "-t", str(threads),
        "-c", "1024",
        "-n", str(n_predict),
        "-ngl", "0",
        "--temp", "0",
        "--no-display-prompt",
    ]
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120.0)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[:250])

    stderr = res.stderr or ""
    matches = BITNET_TIMING_RE.findall(stderr)
    # llama.cpp prints prompt eval time then eval time
    ttft_ms = 0.0
    decode_tps = 0.0
    tokens = n_predict
    for ms_str, runs_str, tps_str in matches:
        # heuristic: prompt eval runs <= prompt length, eval runs ~ n_predict
        if int(runs_str) >= max(2, n_predict // 2) and decode_tps == 0.0:
            tokens = int(runs_str)
            decode_tps = float(tps_str)
        elif ttft_ms == 0.0:
            ttft_ms = float(ms_str)
    if decode_tps == 0.0 and wall_ms > 0:
        decode_tps = round(tokens / (wall_ms / 1000.0), 2)
    return {
        "text": res.stdout.strip(),
        "ttft_ms": round(ttft_ms, 2),
        "decode_tps": round(decode_tps, 2),
        "tokens": tokens,
        "wall_ms": round(wall_ms, 2),
    }


def run_llama_server_step(server_url: str, prompt: str, n_predict: int = 64, template_mode: str = "chat", model_name: str = "bitnet-b1.58-2b4t") -> dict:
    base = server_url.rstrip("/")
    if template_mode == "bitnet_human":
        payload = {
            "prompt": f"<|begin_of_text|>Human: {prompt}\n\nBITNETAssistant: ",
            "n_predict": n_predict,
            "temperature": 0.0,
            "stop": ["<|end_of_text|>", "<|eot_id|>", "Human:"],
        }
        endpoint = f"{base}/completion"
    else:
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": n_predict,
            "temperature": 0.0,
        }
        endpoint = f"{base}/v1/chat/completions"

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=180.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    timings = data.get("timings", {})
    if template_mode == "bitnet_human":
        text = data.get("content", "")
    else:
        text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    tokens = max(1, int(timings.get("predicted_n") or data.get("usage", {}).get("completion_tokens") or n_predict))
    ttft_ms = float(timings.get("prompt_ms", 0.0))
    decode_tps = float(timings.get("predicted_per_second", 0.0))
    if decode_tps == 0.0 and wall_ms > 0:
        decode_tps = tokens / (wall_ms / 1000.0)
    return {
        "text": text.strip(),
        "ttft_ms": round(ttft_ms, 2),
        "decode_tps": round(decode_tps, 2),
        "tokens": tokens,
        "wall_ms": round(wall_ms, 2),
    }


def run_bitnet_server_step(server_url: str, prompt: str, n_predict: int = 64) -> dict:
    return run_llama_server_step(server_url, prompt, n_predict=n_predict, template_mode="chat", model_name="bitnet-b1.58-2b4t")


def parse_server_spec(spec: str) -> tuple[str, str, str, str]:
    parts = [p.strip() for p in spec.split("|")]
    label = parts[0]
    url = parts[1]
    quant = parts[2] if len(parts) > 2 and parts[2] else "INT4_Q4_K_M"
    mode = parts[3] if len(parts) > 3 and parts[3] else "chat"
    return label, url, quant, mode


def run_20_iter_curve(label: str, quant_profile: str, slm_fn, iterations: int = 20, assumed_tdp_w: float = 28.0) -> dict:
    gw = SEAFHybridGateway()
    orch = SEAFDeclarativeOrchestrator(vram_budget_mb=4096, quant_profile=quant_profile)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        mem = SEAFMemoryEngine(db_path=tmp_path / "frames.db", md_dir=tmp_path / "md")

        last_slm = {}

        def _slm_agent(prompt_text: str) -> str:
            nonlocal last_slm
            last_slm = slm_fn(prompt_text)
            return last_slm["text"]

        orch.register_sub_agent("Sanitizer", 256, lambda x: gw.sanitize_payload(x))
        orch.register_sub_agent("SLMReasoner", 2048, _slm_agent)
        orch.register_sub_agent("ScopeAudit", 256, lambda x: mem.store_frame("sda.coding", "iter", x[:80], "INTERNAL", "ExpB"))

        # Warmup 1 iteration
        _ = orch.execute_pipeline([
            {"agent": "Sanitizer", "input": "Warmup edge audit"},
            {"agent": "SLMReasoner", "input": "Summarize edge AI resilience in one sentence."},
            {"agent": "ScopeAudit", "input": "warmup"},
        ])

        trace = []
        for idx in range(iterations):
            prompt = f"Iteration {idx + 1}: Explain why local PII filtering improves industrial edge security in two short sentences."
            res = orch.execute_pipeline([
                {"agent": "Sanitizer", "input": prompt},
                {"agent": "SLMReasoner", "input": prompt},
                {"agent": "ScopeAudit", "input": f"iter_{idx + 1}"},
            ])
            trace.append({
                "iter": idx + 1,
                "pipeline_ms": res["total_execution_time_ms"],
                "ttft_ms": last_slm.get("ttft_ms", 0.0),
                "decode_tps": last_slm.get("decode_tps", 0.0),
                "tokens": last_slm.get("tokens", 0),
                "wall_ms": last_slm.get("wall_ms", 0.0),
            })
            print(f"[{label}] iter {idx + 1}/{iterations}: tps={last_slm.get('decode_tps')} ttft={last_slm.get('ttft_ms')}ms pipe={res['total_execution_time_ms']}ms", flush=True)

    tps_vals = [x["decode_tps"] for x in trace]
    ttft_vals = [x["ttft_ms"] for x in trace]
    pipe_vals = [x["pipeline_ms"] for x in trace]
    total_tokens = max(1, sum(x["tokens"] for x in trace))
    total_wall_s = sum(x["wall_ms"] for x in trace) / 1000.0
    est_mj_per_mtok = round((assumed_tdp_w * total_wall_s / total_tokens), 2)  # J/tok == MJ/Mtok

    first3 = sum(tps_vals[:3]) / max(1, len(tps_vals[:3]))
    last3 = sum(tps_vals[-3:]) / max(1, len(tps_vals[-3:]))
    degradation_pct = round(((first3 - last3) / first3) * 100.0, 2) if first3 > 0 else 0.0

    return {
        "model": label,
        "quant_profile": quant_profile,
        "iterations": iterations,
        "mean_decode_tps": round(sum(tps_vals) / len(tps_vals), 2),
        "mean_ttft_ms": round(sum(ttft_vals) / len(ttft_vals), 2),
        "p95_pipeline_ms": round(percentile(pipe_vals, 0.95), 2),
        "throughput_degradation_pct": degradation_pct,
        "est_energy_mj_per_mtok": est_mj_per_mtok,
        "assumed_power_w": assumed_tdp_w,
        "rss_mb": telemetry.sample()["process_rss_mb"],
        "trace": trace,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iterations", type=int, default=20)
    ap.add_argument("--n-predict", type=int, default=64)
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--ollama-models", nargs="*", default=["qwen2.5:1.5b"])
    ap.add_argument("--bitnet-cli", default="")
    ap.add_argument("--bitnet-model", default="")
    ap.add_argument("--bitnet-server-url", default="")
    ap.add_argument("--server-models", nargs="*", default=[], help="label|url[|quant|template_mode]")
    ap.add_argument("--bitnet-threads", type=int, default=8)
    ap.add_argument("--power-w", type=float, default=28.0)
    ap.add_argument("--host-tag", default="pc_cpu")
    ap.add_argument("--out-dir", default=str(ROOT / "benchmarks" / "results"))
    ap.add_argument("--merge", action="store_true", help="Merge curves by model label into existing output JSON")
    args = ap.parse_args()

    curves = []
    for m in args.ollama_models:
        curves.append(
            run_20_iter_curve(
                f"{m}-cpu",
                "INT4_AUTOROUND",
                lambda p, model=m: run_ollama_cpu_step(model, p, args.ollama_url, args.n_predict),
                iterations=args.iterations,
                assumed_tdp_w=args.power_w,
            )
        )
    for spec in args.server_models:
        label, url, quant, mode = parse_server_spec(spec)
        curves.append(
            run_20_iter_curve(
                label,
                quant,
                lambda p, u=url, md=mode, lb=label: run_llama_server_step(u, p, args.n_predict, template_mode=md, model_name=lb),
                iterations=args.iterations,
                assumed_tdp_w=args.power_w,
            )
        )
    if args.bitnet_server_url:
        curves.append(
            run_20_iter_curve(
                "bitnet-b1.58-2b4t",
                "W1.58A8",
                lambda p: run_bitnet_server_step(args.bitnet_server_url, p, args.n_predict),
                iterations=args.iterations,
                assumed_tdp_w=args.power_w,
            )
        )
    elif args.bitnet_cli and args.bitnet_model:
        curves.append(
            run_20_iter_curve(
                "bitnet-b1.58-2b4t",
                "W1.58A8",
                lambda p: run_bitnet_cpu_step(args.bitnet_cli, args.bitnet_model, p, args.bitnet_threads, args.n_predict),
                iterations=args.iterations,
                assumed_tdp_w=args.power_w,
            )
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"exp_b_{args.host_tag}.json"
    if args.merge and out_file.exists():
        existing = json.loads(out_file.read_text(encoding="utf-8")).get("curves", [])
        new_labels = {c["model"] for c in curves}
        curves = [c for c in existing if c.get("model") not in new_labels] + curves
    payload = {"experiment": "ExpB_Thermal_Energy_20Iter", "host_tag": args.host_tag, "curves": curves}
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[Exp B] Saved {out_file}")


if __name__ == "__main__":
    main()
