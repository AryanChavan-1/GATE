"""Tests for Phase 2 true-edge upgrades (telemetry fallback, 1.58-bit, bare-metal, JSON gate, TMO routing, CLI)."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from seaf_agent import cli
from seaf_agent.gateway import SEAFHybridGateway
from seaf_agent.hardware_adapter import EdgeHardwareAdapter, HardwareAdapterConfig, QUANT_PROFILES
from seaf_agent.orchestrator import SEAFDeclarativeOrchestrator
from seaf_agent.sycl_adapter import SYCLHardwareAdapter, SYCLAdapterConfig, QUANT_PROFILES as SYCL_QUANT_PROFILES
from seaf_agent.sovereign_connector import BareMetalApplianceBackend, BitNetBackend
from seaf_agent.telemetry import parse_proc_meminfo
from seaf_agent.tools.filters import recover_and_validate_tool_call


def test_proc_meminfo_and_android_gpu_guard(monkeypatch):
    sample = "MemTotal:       8192000 kB\nMemFree:        1024000 kB\nMemAvailable:   1638400 kB\n"
    total_mb, avail_mb, used_mb, pct = parse_proc_meminfo(sample)
    assert total_mb == 8000.0
    assert avail_mb == 1600.0
    assert used_mb == 6400.0
    assert pct == 80.0

    monkeypatch.setenv("TERMUX_VERSION", "0.118.0")
    hw = EdgeHardwareAdapter(HardwareAdapterConfig(model_id="qwen2.5-1.5b", vram_budget_mb=4096))
    assert hw.resolve_backend() == "cpu-android-no-gpu"
    assert hw.compute_max_gpu_layers() == 0

    sycl = SYCLHardwareAdapter(SYCLAdapterConfig(model_id="qwen2.5-1.5b", vram_budget_mb=4096))
    assert sycl.compute_n_gpu_layers() == 0
    assert "--n-gpu-layers" in sycl.build_command()
    cmd = sycl.build_command()
    assert cmd[cmd.index("--n-gpu-layers") + 1] == "0"


def test_w158a8_consolidation_and_orchestrator():
    assert QUANT_PROFILES is SYCL_QUANT_PROFILES
    hw = EdgeHardwareAdapter(HardwareAdapterConfig(model_id="bitnet-b1.58-2b4t", quantization_profile="W1.58A8", vram_budget_mb=2048))
    est = hw.estimate_vram()
    assert est["quantization"] == "I2_S"
    assert est["scale"] == 5.0
    assert est["weights_mb"] == 409.6
    assert est["fits"] is True

    orch = SEAFDeclarativeOrchestrator(vram_budget_mb=2048, quant_profile="W1.58A8")
    orch.register_sub_agent("BitNetWorker", memory_cost_mb=2048, task_func=lambda x: f"ok:{x}")
    res = orch.execute_pipeline([{"agent": "BitNetWorker", "input": "ping"}])
    assert res["quantization_scale"] == 5.0
    assert res["vram_peak_mb"] == 409.6
    assert res["step_results"][0]["output"] == "ok:ping"


def test_bitnet_command_and_bare_metal_http():
    bn = BitNetBackend(cli_path="bitnet-cli", model_path="/models/b158.gguf", threads=4, ctx_size=1024)
    cmd = bn.build_command("hello")
    assert "-ngl" in cmd and cmd[cmd.index("-ngl") + 1] == "0"
    assert "-t" in cmd and cmd[cmd.index("-t") + 1] == "4"
    assert "-st" in cmd and "--simple-io" in cmd

    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            _ = self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            body = json.dumps({"choices": [{"message": {"content": "BARE_METAL_OK"}}]}).encode("utf-8")
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        client = BareMetalApplianceBackend(endpoint=f"http://127.0.0.1:{port}/v1/chat/completions")
        out = client.send_chat("ping")
        assert out["status"] == "SUCCESS"
        assert out["text"] == "BARE_METAL_OK"
        assert out["backend"] == "bare-metal-appliance"
    finally:
        server.shutdown()
        server.server_close()


def test_sub2b_json_recovery_and_schema_gate():
    schemas = {
        "read_sensor": {
            "required": ["sensor_id", "samples"],
            "properties": {
                "sensor_id": {"type": "string"},
                "samples": {"type": "integer"},
            },
        }
    }

    strict_ok = '{"tool": "read_sensor", "arguments": {"sensor_id": "temp_1", "samples": 5}}'
    r1 = recover_and_validate_tool_call(strict_ok, schemas)
    assert r1["valid"] and r1["strict_raw_valid"]

    fenced = 'Sure! Here is the call:\n```json\n{"tool": "read_sensor", "arguments": {"sensor_id": "temp_1", "samples": 5}}\n```\nHope this helps!'
    r2 = recover_and_validate_tool_call(fenced, schemas)
    assert r2["valid"] is True and r2["strict_raw_valid"] is False

    extra = '{"tool": "read_sensor", "arguments": {"sensor_id": "temp_1", "samples": 5, "rogue": 1}}'
    assert recover_and_validate_tool_call(extra, schemas)["error_category"] == "extra_param"

    missing = '{"tool": "read_sensor", "arguments": {"sensor_id": "temp_1"}}'
    assert recover_and_validate_tool_call(missing, schemas)["error_category"] == "missing_param"

    bool_as_int = '{"tool": "read_sensor", "arguments": {"sensor_id": "temp_1", "samples": true}}'
    assert recover_and_validate_tool_call(bool_as_int, schemas)["error_category"] == "type_mismatch"

    unknown = '{"tool": "drop_table", "arguments": {}}'
    assert recover_and_validate_tool_call(unknown, schemas)["error_category"] == "unknown_tool"

    garbage = "I cannot produce JSON right now."
    assert recover_and_validate_tool_call(garbage, schemas)["error_category"] == "json_recovery_error"


def test_tmo_routing_preserves_invariant1(monkeypatch):
    gw = SEAFHybridGateway()
    # Even with tier=3 and bare_metal override, PII must remain locked locally
    pii_route = gw.route_request("Audit SSN 123-45-6789 urgently", task_complexity_tier=3)
    assert pii_route["destination"] == "LOCAL_OFFLINE_EDGE"

    # Non-PII tier-3 offloads to bare_metal when configured
    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            _ = self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "APPLIANCE_ACK"}}]}).encode("utf-8"))

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        monkeypatch.setattr("seaf_agent.gateway.BAREMETAL_APPLIANCE_URL", f"http://127.0.0.1:{port}/v1/chat/completions")
        res = gw.execute_routed_request("Summarize public RISC-V edge benchmarks", task_complexity_tier=3, tier3_target="bare_metal")
        assert res["destination"] == "BARE_METAL_APPLIANCE"
        assert res["execution"]["text"] == "APPLIANCE_ACK"
    finally:
        server.shutdown()
        server.server_close()


def test_headless_cli_and_zero_gui_imports(capsys):
    assert cli.main(["status"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert "telemetry" in out and "detected_backend" in out
    assert "customtkinter" not in sys.modules
    assert "langchain" not in sys.modules

    rc = cli.main([
        "validate-tool",
        "--raw", "```json\n{\"tool\": \"ping\", \"arguments\": {\"host\": \"edge01\"}}\n```",
        "--schemas", json.dumps({"ping": {"required": ["host"], "properties": {"host": {"type": "string"}}}}),
    ])
    assert rc == 0


def test_npu_safe_rag_profile():
    pytest.importorskip("langchain_chroma")
    from seaf_agent.rag import SEAFRAGEngine

    eng = SEAFRAGEngine(npu_safe=True)
    assert eng.get_chunk_params() == {"chunk_size": 1000, "chunk_overlap": 500, "top_k": 7}
