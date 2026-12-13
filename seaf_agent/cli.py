"""
seaf_agent.cli — Headless CLI Entrypoint (no CustomTkinter / LangChain imports).
Keeps core RSS ~30 MB on smartphones (Termux), SBCs, and SSH nodes.
"""

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from seaf_agent.gateway import SEAFHybridGateway
from seaf_agent.hardware_adapter import EdgeHardwareAdapter
from seaf_agent.telemetry import telemetry
from seaf_agent.tools.filters import recover_and_validate_tool_call


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="seaf_agent.cli", description="SEAF-SDA Headless Edge CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Print live edge telemetry, detected backend, and RSS")

    route_p = sub.add_parser("route", help="Inspect PII and route/execute a prompt")
    route_p.add_argument("--prompt", required=True)
    route_p.add_argument("--tier", type=int, default=1)
    route_p.add_argument("--target", default="auto", choices=["auto", "bare_metal", "sovereign_vdc", "local_bitnet"])
    route_p.add_argument("--dry-run", action="store_true")

    tool_p = sub.add_parser("validate-tool", help="Run deterministic sub-2B JSON recovery + schema gate")
    tool_p.add_argument("--raw", required=True, help="Raw SLM response string")
    tool_p.add_argument("--schemas", required=True, help="JSON dict of allowed tool schemas")

    sub.add_parser("demo", help="Run the headless 3-pillar SEAF verification suite")

    args = parser.parse_args(argv)

    if args.command == "status":
        hw = telemetry.sample()
        adapter = EdgeHardwareAdapter()
        print(json.dumps({"telemetry": hw, "detected_backend": adapter.resolve_backend()}, indent=2))
        return 0

    if args.command == "route":
        gw = SEAFHybridGateway()
        if args.dry_run:
            res = gw.route_request(args.prompt, task_complexity_tier=args.tier)
            if res["destination"] == "SOVEREIGN_CLOUD":
                sanitized = gw.sanitize_payload(args.prompt)
                res["tmo_routing"] = gw.score_tier3_targets(sanitized, target_override=args.target)
        else:
            res = gw.execute_routed_request(args.prompt, task_complexity_tier=args.tier, tier3_target=args.target)
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "validate-tool":
        schemas = json.loads(args.schemas)
        res = recover_and_validate_tool_call(args.raw, schemas)
        print(json.dumps(res, indent=2))
        return 0 if res["valid"] else 1

    if args.command == "demo":
        from seaf_agent.run_seaf_demo import run_seaf_verification
        run_seaf_verification()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
