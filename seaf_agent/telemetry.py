"""
seaf_agent.telemetry — Live Hardware Telemetry for AI PCs, SBCs & Mobile Nodes.
Reads:
- Host RAM (total, used, available, percent) via psutil or stdlib /proc/meminfo fallback
- Process RSS (memory occupied by current agent process)
- CPU utilization
- GPU VRAM (used, total) via cached nvidia-smi / xpu-smi probes (disabled on Android/Termux)
- Edge host capabilities (arch, Android/Termux detection, Hailo-10H / QAIRT NPU detection)
"""

import os
import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, Tuple

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover - mobile / minimal Termux fallback
    psutil = None

from seaf_agent.config import RAM_PRESSURE_THRESHOLD_PCT, GPU_CACHE_TTL_SEC


def is_android_environment() -> bool:
    """Detect Android / Termux user-space where mobile GPU offloading must be disabled."""
    return bool(
        os.getenv("TERMUX_VERSION")
        or os.getenv("ANDROID_ROOT")
        or os.getenv("ANDROID_DATA")
        or Path("/system/build.prop").exists()
    )


def detect_npu_backend() -> str:
    """Detect edge NPU availability (Hailo-10H or Qualcomm QAIRT/QNN)."""
    if os.getenv("SEAF_FORCE_NPU"):
        return os.getenv("SEAF_FORCE_NPU", "none").lower()
    if Path("/dev/hailo0").exists() or os.getenv("HAILO_RT_LIB"):
        return "hailo-10h"
    if os.getenv("QNN_SDK_ROOT") or os.getenv("QAIRT_SDK_ROOT"):
        return "qairt-qnn"
    return "none"


def parse_proc_meminfo(meminfo_text: str) -> Tuple[float, float, float, float]:
    """Parse Linux /proc/meminfo text -> (total_mb, available_mb, used_mb, ram_percent)."""
    fields_kb: Dict[str, float] = {}
    for line in meminfo_text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if parts and parts[0].isdigit():
            fields_kb[key.strip()] = float(parts[0])

    total_kb = fields_kb.get("MemTotal", 0.0)
    avail_kb = fields_kb.get("MemAvailable", fields_kb.get("MemFree", 0.0))
    used_kb = max(0.0, total_kb - avail_kb)
    pct = round((used_kb / total_kb) * 100.0, 1) if total_kb > 0 else 0.0
    return (
        round(total_kb / 1024.0, 1),
        round(avail_kb / 1024.0, 1),
        round(used_kb / 1024.0, 1),
        pct,
    )


def _read_proc_rss_mb() -> float:
    """Read current process VmRSS from /proc/self/status when psutil is absent."""
    status_path = Path("/proc/self/status")
    if status_path.exists():
        try:
            for line in status_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        return round(float(parts[1]) / 1024.0, 2)
        except Exception:
            pass
    return 0.0


class SystemTelemetry:
    def __init__(self, pressure_threshold_pct: float = RAM_PRESSURE_THRESHOLD_PCT,
                 gpu_cache_ttl_s: float = GPU_CACHE_TTL_SEC):
        self.pressure_threshold_pct = pressure_threshold_pct
        self.gpu_cache_ttl_s = gpu_cache_ttl_s
        self._gpu_cache: Dict[str, Any] = {
            "ts": 0.0,
            "value": (0.0, 0.0, "uninitialized")
        }

    def _probe_gpu_mem(self) -> Tuple[float, float, str]:
        """
        Probe GPU memory (used_mb, total_mb, source).
        Cached with TTL to prevent subprocess latency from impacting scheduling.
        """
        now = time.monotonic()
        if (now - self._gpu_cache["ts"]) < self.gpu_cache_ttl_s:
            return self._gpu_cache["value"]

        # Guardrail: mobile GPUs suffer OS frequency-floor shutdowns under LLM load
        if is_android_environment():
            val = (0.0, 0.0, "disabled-mobile-gpu")
            self._gpu_cache = {"ts": now, "value": val}
            return val

        # 1. NVIDIA probe
        if shutil.which("nvidia-smi"):
            try:
                res = subprocess.run(
                    ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,nounits,noheader"],
                    capture_output=True, text=True, timeout=2.0
                )
                if res.returncode == 0 and res.stdout.strip():
                    line = res.stdout.strip().splitlines()[0]
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 2:
                        used = float(parts[0])
                        total = float(parts[1])
                        val = (used, total, "nvidia-smi")
                        self._gpu_cache = {"ts": now, "value": val}
                        return val
            except Exception:
                pass

        # 2. Intel XPU probe
        if shutil.which("xpu-smi"):
            try:
                res = subprocess.run(
                    ["xpu-smi", "discovery"],
                    capture_output=True, text=True, timeout=2.0
                )
                if res.returncode == 0:
                    val = (0.0, 0.0, "xpu-smi-present")
                    self._gpu_cache = {"ts": now, "value": val}
                    return val
            except Exception:
                pass

        val = (0.0, 0.0, "no-gpu-detected")
        self._gpu_cache = {"ts": now, "value": val}
        return val

    def sample(self) -> Dict[str, Any]:
        """Sample host RAM, CPU, RSS, GPU, and edge capability metrics."""
        if psutil is not None:
            vm = psutil.virtual_memory()
            ram_total_mb = round(vm.total / (1024 * 1024), 1)
            ram_available_mb = round(vm.available / (1024 * 1024), 1)
            ram_used_mb = round(vm.used / (1024 * 1024), 1)
            ram_pct = float(vm.percent)
            proc_rss = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
            cpu_pct = float(psutil.cpu_percent(interval=None))
            telemetry_source = "psutil"
        else:
            meminfo_path = Path("/proc/meminfo")
            if meminfo_path.exists():
                ram_total_mb, ram_available_mb, ram_used_mb, ram_pct = parse_proc_meminfo(
                    meminfo_path.read_text(encoding="utf-8", errors="ignore")
                )
                telemetry_source = "proc_meminfo"
            else:
                ram_total_mb, ram_available_mb, ram_used_mb, ram_pct = (0.0, 0.0, 0.0, 0.0)
                telemetry_source = "unavailable"
            proc_rss = _read_proc_rss_mb()
            cpu_pct = 0.0

        gpu_used_mb, gpu_total_mb, gpu_source = self._probe_gpu_mem()
        under_pressure = ram_pct >= self.pressure_threshold_pct

        gpu_pct = 0.0
        if gpu_total_mb > 0:
            gpu_pct = round((gpu_used_mb / gpu_total_mb) * 100.0, 1)

        return {
            "ram_total_mb": ram_total_mb,
            "ram_available_mb": ram_available_mb,
            "ram_used_mb": ram_used_mb,
            "ram_percent": ram_pct,
            "cpu_percent": cpu_pct,
            "process_rss_mb": proc_rss,
            "gpu_used_mb": round(gpu_used_mb, 1),
            "gpu_total_mb": round(gpu_total_mb, 1),
            "gpu_percent": gpu_pct,
            "gpu_source": gpu_source,
            "under_pressure": under_pressure,
            "telemetry_source": telemetry_source,
            "arch": platform.machine().lower(),
            "is_android": is_android_environment(),
            "npu_backend": detect_npu_backend(),
            "timestamp": time.time(),
        }


# Global singleton instance for easy import
telemetry = SystemTelemetry()
