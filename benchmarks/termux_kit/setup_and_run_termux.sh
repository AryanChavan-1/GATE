#!/usr/bin/env bash
# One-command Samsung Galaxy A27 (Termux ARM64) SEAF-SDA Experiment Kit
# Usage inside Termux:
#   bash setup_and_run_termux.sh [BARE_METAL_LAN_URL]
# Example:
#   bash setup_and_run_termux.sh http://192.168.1.50:8080/v1/chat/completions
set -euo pipefail

BARE_METAL_URL="${1:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
OUT_DIR="$REPO_ROOT/benchmarks/results"
mkdir -p "$OUT_DIR"

echo "=== [1/4] Checking Termux / ARM64 dependencies ==="
if command -v pkg >/dev/null 2>&1; then
  pkg update -y && pkg install -y python git clang cmake ninja
fi

echo "=== [2/4] Verifying Headless SEAF Status & RSS ==="
cd "$REPO_ROOT"
python3 -m seaf_agent.cli status

echo "=== [3/4] Running Exp A (Mobile SEAF Overhead, /proc/meminfo, 0% Leakage) ==="
python3 benchmarks/run_exp_a_overhead.py --host-tag galaxy_a27_termux --out-dir "$OUT_DIR"

if [ -n "$BARE_METAL_URL" ]; then
  echo "=== [4/4] Running Exp D (Phone -> Bare-Metal Wi-Fi Offload + PII Containment) ==="
  SEAF_BAREMETAL_URL="$BARE_METAL_URL" python3 - <<'PY'
import json, os, time
from pathlib import Path
from seaf_agent.gateway import SEAFHybridGateway

gw = SEAFHybridGateway()
t0 = time.perf_counter()
pii_res = gw.route_request("Audit SSN 123-45-6789 salary $125,000", task_complexity_tier=3)
assert pii_res["destination"] == "LOCAL_OFFLINE_EDGE"

t1 = time.perf_counter()
bm_res = gw.execute_routed_request(
    "Summarize distributed edge AI resilience for industrial 5G nodes.",
    task_complexity_tier=3,
    tier3_target="bare_metal",
)
bm_ms = round((time.perf_counter() - t1) * 1000.0, 2)
out = {
    "experiment": "ExpD_Phone_To_BareMetal",
    "pii_containment": pii_res["destination"] == "LOCAL_OFFLINE_EDGE",
    "bare_metal_destination": bm_res["destination"],
    "end_to_end_ms": bm_ms,
    "execution": bm_res["execution"],
}
Path("benchmarks/results/exp_d_galaxy_a27_termux.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
PY
else
  echo "=== [4/4] Skipping live Exp D Wi-Fi offload (pass PC LAN URL as arg 1 when ready) ==="
fi
