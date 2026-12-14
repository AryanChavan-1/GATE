"""
seaf_agent.sovereign_connector — Multi-Tier Edge & Sovereign Connectors (SEAF Pillar 4).
Provides:
1. BitNetBackend: bitnet.cpp (llama-cli) subprocess adapter for W1.58A8 CPU inference
2. BareMetalApplianceBackend: OpenAI-compatible HTTP/SSE client for llm.asm (:8080) & ModelOS (:8000)
3. SovereignVDCConnector: Circuit-breaker REST connector with fail-safe local fallback (Pitfall 4)
"""

import json
import logging
import shutil
import subprocess
import time
import urllib.request
import urllib.error
from typing import Dict, Any, Optional

from seaf_agent.config import (
    BAREMETAL_APPLIANCE_URL,
    BAREMETAL_MODEL,
    BITNET_CLI_PATH,
    BITNET_MODEL_PATH,
    LOCAL_FALLBACK_SLM,
    OLLAMA_BASE_URL,
    SOVEREIGN_CLOUD_MODEL,
    SOVEREIGN_VDC_ENDPOINT,
)

log = logging.getLogger("seaf.connector")


class BitNetBackend:
    """Invoke bitnet.cpp (llama-cli) for W1.58A8 ternary CPU inference with zero GPU reliance."""

    def __init__(
        self,
        cli_path: str = BITNET_CLI_PATH,
        model_path: str = BITNET_MODEL_PATH,
        threads: int = 8,
        ctx_size: int = 2048,
        n_predict: int = 256,
        timeout_s: float = 60.0,
    ):
        self.cli_path = cli_path
        self.model_path = model_path
        self.threads = threads
        self.ctx_size = ctx_size
        self.n_predict = n_predict
        self.timeout_s = timeout_s

    def is_available(self) -> bool:
        return bool(shutil.which(self.cli_path))

    def build_command(self, prompt: str) -> list:
        return [
            self.cli_path,
            "-m", self.model_path,
            "-p", prompt,
            "-t", str(self.threads),
            "-c", str(self.ctx_size),
            "-n", str(self.n_predict),
            "-ngl", "0",
            "-st",
            "--simple-io",
            "--no-display-prompt",
        ]

    def generate(self, prompt: str) -> Dict[str, Any]:
        if not self.is_available():
            return {
                "backend": "bitnet-unavailable",
                "model": "bitnet-b1.58-2b4t",
                "text": "",
                "status": "UNAVAILABLE",
                "error": f"bitnet.cpp binary not found: {self.cli_path}",
            }
        t0 = time.perf_counter()
        try:
            res = subprocess.run(
                self.build_command(prompt),
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if res.returncode == 0:
                return {
                    "backend": "bitnet.cpp",
                    "model": "bitnet-b1.58-2b4t",
                    "text": res.stdout.strip(),
                    "elapsed_ms": elapsed_ms,
                    "status": "SUCCESS",
                }
            return {
                "backend": "bitnet.cpp",
                "model": "bitnet-b1.58-2b4t",
                "text": res.stdout.strip(),
                "elapsed_ms": elapsed_ms,
                "status": "ERROR",
                "error": res.stderr.strip()[:300],
            }
        except Exception as exc:
            return {
                "backend": "bitnet.cpp",
                "model": "bitnet-b1.58-2b4t",
                "text": "",
                "status": "ERROR",
                "error": str(exc),
            }


class BareMetalApplianceBackend:
    """OpenAI-compatible HTTP/SSE client for bare-metal llm.asm (:8080) & ModelOS (:8000)."""

    def __init__(
        self,
        endpoint: str = BAREMETAL_APPLIANCE_URL,
        model: str = BAREMETAL_MODEL,
        timeout_s: float = 15.0,
    ):
        self.endpoint = endpoint
        self.model = model
        self.timeout_s = timeout_s

    @staticmethod
    def _parse_sse_stream(resp) -> str:
        chunks = []
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            payload_str = line[5:].strip()
            if payload_str == "[DONE]":
                break
            try:
                obj = json.loads(payload_str)
                delta = obj.get("choices", [{}])[0].get("delta", {}).get("content", "")
                if delta:
                    chunks.append(delta)
            except json.JSONDecodeError:
                continue
        return "".join(chunks)

    def send_chat(
        self,
        sanitized_prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt or "You are a bare-metal edge inference appliance."},
                {"role": "user", "content": sanitized_prompt},
            ],
            "max_tokens": max_tokens,
            "stream": stream,
        }
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            if stream:
                text = self._parse_sse_stream(resp)
            else:
                data = json.loads(resp.read().decode("utf-8"))
                text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return {
            "backend": "bare-metal-appliance",
            "endpoint": self.endpoint,
            "model": self.model,
            "text": text,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "status": "SUCCESS",
        }


class SovereignVDCConnector:
    def __init__(
        self,
        endpoint: str = SOVEREIGN_VDC_ENDPOINT,
        model: str = SOVEREIGN_CLOUD_MODEL,
        fallback_model: str = LOCAL_FALLBACK_SLM,
        ollama_base: str = OLLAMA_BASE_URL,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 30.0,
        request_timeout_s: float = 3.0,
    ):
        self.endpoint = endpoint
        self.model = model
        self.fallback_model = fallback_model
        self.ollama_base = ollama_base
        self.failure_threshold = failure_threshold
        self.recovery_timeout_s = recovery_timeout_s
        self.request_timeout_s = request_timeout_s

        # Circuit breaker state: CLOSED | OPEN | HALF_OPEN
        self.state = "CLOSED"
        self.failure_count = 0
        self.last_failure_time = 0.0

    def _execute_local_fallback(self, prompt: str, reason: str) -> Dict[str, Any]:
        """
        Pitfall 4: Fail-safe seamlessly to local phi4-mini execution
        without bubbling unhandled errors to the UI or caller.
        """
        log.info("Sovereign Connector fallback to local edge (%s) reason: %s", self.fallback_model, reason)
        url = f"{self.ollama_base.rstrip('/')}/api/generate"
        payload = {
            "model": self.fallback_model,
            "prompt": prompt,
            "stream": False,
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {
                    "backend": "ollama-fallback",
                    "model": self.fallback_model,
                    "text": data.get("response", ""),
                    "status": "FALLBACK_SUCCESS",
                    "circuit_breaker": self.state,
                    "fallback_reason": reason,
                }
        except Exception as exc:
            # Absolute deterministic edge stub
            return {
                "backend": "edge-stub",
                "model": self.fallback_model,
                "text": f"[LOCAL_EDGE_SYNTHESIS] Processed on local edge: {prompt[:80]}",
                "status": "OFFLINE_STUB_SUCCESS",
                "circuit_breaker": self.state,
                "fallback_reason": f"{reason} -> local Ollama offline ({exc})",
            }

    def send_sovereign_request(
        self,
        sanitized_prompt: str,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatches request to air-gapped Sovereign VDC endpoint with circuit breaking.
        """
        now = time.monotonic()

        # Check circuit breaker
        if self.state == "OPEN":
            if (now - self.last_failure_time) > self.recovery_timeout_s:
                self.state = "HALF_OPEN"
                log.info("Circuit breaker entering HALF_OPEN probe state")
            else:
                return self._execute_local_fallback(
                    sanitized_prompt,
                    reason=f"Circuit breaker is OPEN (tripped {round(now - self.last_failure_time, 1)}s ago)"
                )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt or "You are a sovereign enterprise assistant."},
                {"role": "user", "content": sanitized_prompt},
            ],
            "stream": False,
        }

        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.request_timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                # On success, reset circuit breaker
                self.failure_count = 0
                self.state = "CLOSED"
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                return {
                    "backend": "sovereign-vdc",
                    "model": self.model,
                    "text": content,
                    "status": "SUCCESS",
                    "circuit_breaker": "CLOSED",
                }
        except Exception as exc:
            self.failure_count += 1
            self.last_failure_time = now
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
                log.warning("Circuit breaker tripped to OPEN after %d consecutive failures", self.failure_count)

            return self._execute_local_fallback(
                sanitized_prompt,
                reason=f"Sovereign VDC request failed ({exc})"
            )

    def send_bare_metal_request(
        self,
        sanitized_prompt: str,
        system_prompt: Optional[str] = None,
        endpoint: str = BAREMETAL_APPLIANCE_URL,
        model: str = BAREMETAL_MODEL,
        stream: bool = False,
    ) -> Dict[str, Any]:
        """Offloads sanitized Tier-3 prompt to bare-metal llm.asm/ModelOS with local fallback."""
        client = BareMetalApplianceBackend(endpoint=endpoint, model=model, timeout_s=self.request_timeout_s)
        try:
            res = client.send_chat(sanitized_prompt, system_prompt=system_prompt, stream=stream)
            res["circuit_breaker"] = "CLOSED"
            return res
        except Exception as exc:
            return self._execute_local_fallback(
                sanitized_prompt,
                reason=f"Bare-metal appliance unavailable ({exc})",
            )


# Global instances
bitnet_backend = BitNetBackend()
bare_metal_backend = BareMetalApplianceBackend()
sovereign_connector = SovereignVDCConnector()
