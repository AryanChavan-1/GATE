"""
seaf_agent.hardware_adapter — Consolidated Hardware Profile & Offload Adapter.
Supports:
- Native 1.58-bit ternary (W1.58A8 / BitNet b1.58) and INT4 AutoRound profiles
- Memory fit estimation (weights + KV-cache + runtime overhead)
- Multi-tier backend detection: CUDA, Intel SYCL, Hailo-10H / QAIRT NPUs, ARM64/x86 CPU-only
- Android mobile GPU offload protection (-ngl 0) to avoid OS thermal shutdowns
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
import platform
import shutil

from seaf_agent.config import VRAM_BUDGET_MB, QUANTIZATION_PROFILE, BASE_CONTEXT_WINDOW
from seaf_agent.telemetry import detect_npu_backend, is_android_environment

QUANT_PROFILES = {
    "W1.58A8":        {"scale": 5.0, "gguf": "I2_S",   "bpp": 0.2},
    "BITNET_1_58":    {"scale": 5.0, "gguf": "I2_S",   "bpp": 0.2},
    "INT4_AUTOROUND": {"scale": 4.0, "gguf": "Q4_K_M", "bpp": 0.5},
    "Q4_K_M":         {"scale": 4.0, "gguf": "Q4_K_M", "bpp": 0.5},
    "Q5_K_M":         {"scale": 3.2, "gguf": "Q5_K_M", "bpp": 0.625},
    "Q8_0":           {"scale": 2.0, "gguf": "Q8_0",   "bpp": 1.0},
    "F16":            {"scale": 1.0, "gguf": "F16",    "bpp": 2.0},
}

MODEL_FP16_GB = {
    "qwen2.5:0.5b": 1.0,
    "qwen2.5-0.5b": 1.0,
    "qwen3-0.6b": 1.2,
    "llama3.2:1b": 2.0,
    "bitnet-b1.58-2b4t": 2.0,
    "qwen2.5-1.5b": 3.0,
    "llama3.2:3b": 6.0,
    "phi4-mini:latest": 7.6,
    "phi4-mini": 7.6,
    "phi-3-mini": 7.6,
    "mistral:7b": 14.0,
    "mistral:7b-instruct-q4_K_M": 14.0,
    "qwen2.5-coder:7b": 14.0,
    "qwen2.5:7b": 14.0,
}

MODEL_TOTAL_LAYERS = {
    "qwen2.5:0.5b": 24,
    "qwen2.5-0.5b": 24,
    "qwen3-0.6b": 28,
    "llama3.2:1b": 16,
    "bitnet-b1.58-2b4t": 30,
    "qwen2.5-1.5b": 28,
    "llama3.2:3b": 28,
    "phi4-mini": 32,
    "phi4-mini:latest": 32,
    "phi-3-mini": 32,
    "mistral:7b": 32,
    "mistral:7b-instruct-q4_K_M": 32,
    "qwen2.5-coder:7b": 28,
    "qwen2.5:7b": 28,
}


def detect_edge_backend() -> str:
    """Detect active edge compute backend while guarding mobile GPUs."""
    if is_android_environment():
        return "cpu-android-no-gpu"
    npu = detect_npu_backend()
    if npu != "none":
        return f"npu-{npu}"
    if shutil.which("nvidia-smi"):
        return "cuda"
    if shutil.which("xpu-smi"):
        return "sycl"
    arch = platform.machine().lower()
    if arch in ("aarch64", "arm64"):
        return "cpu-arm64"
    return "cpu-x86_64"


@dataclass
class HardwareAdapterConfig:
    model_id: str = "qwen2.5-coder:7b"
    vram_budget_mb: int = VRAM_BUDGET_MB
    quantization_profile: str = QUANTIZATION_PROFILE
    ctx_size: int = BASE_CONTEXT_WINDOW
    n_gpu_layers: Optional[int] = None
    backend: str = "auto"  # auto | cuda | sycl | cpu | cpu-android-no-gpu | npu-hailo-10h | npu-qairt-qnn


class EdgeHardwareAdapter:
    def __init__(self, config: Optional[HardwareAdapterConfig] = None):
        self.config = config or HardwareAdapterConfig()

    def resolve_backend(self) -> str:
        """Resolve effective execution backend."""
        if self.config.backend == "auto":
            return detect_edge_backend()
        return self.config.backend

    def estimate_vram(self, model_id: Optional[str] = None, ctx_size: Optional[int] = None) -> Dict[str, Any]:
        """
        Calculates memory needed:
        weights_mb = (fp16_gb * 1024) / quant_scale
        kv_cache_mb ~= (ctx_size / 2048) * (model_fp16_gb * 18)
        runtime_overhead_mb ~= 512 MB (128 MB for CPU 1.58-bit)
        """
        mid = model_id or self.config.model_id
        ctx = ctx_size or self.config.ctx_size
        profile = QUANT_PROFILES.get(self.config.quantization_profile, QUANT_PROFILES["INT4_AUTOROUND"])
        scale = profile["scale"]

        fp16_gb = MODEL_FP16_GB.get(mid, 7.0)
        weights_mb = (fp16_gb * 1024.0) / scale
        kv_mb = (ctx / 2048.0) * (fp16_gb * 18.0)
        overhead_mb = 128.0 if profile["gguf"] == "I2_S" else 512.0

        total_mb = weights_mb + kv_mb + overhead_mb
        fits = total_mb <= self.config.vram_budget_mb
        headroom_mb = self.config.vram_budget_mb - total_mb

        return {
            "model_id": mid,
            "quantization": profile["gguf"],
            "scale": scale,
            "weights_mb": round(weights_mb, 1),
            "kv_cache_mb": round(kv_mb, 1),
            "overhead_mb": round(overhead_mb, 1),
            "total_estimated_mb": round(total_mb, 1),
            "vram_budget_mb": self.config.vram_budget_mb,
            "fits": fits,
            "headroom_mb": round(headroom_mb, 1),
            "utilization_pct": round((total_mb / self.config.vram_budget_mb) * 100.0, 1),
            "backend": self.resolve_backend(),
        }

    def compute_max_gpu_layers(self, model_id: Optional[str] = None) -> int:
        """Determines how many layers can safely be placed on GPU (0 on mobile/CPU-only)."""
        backend = self.resolve_backend()
        if backend.startswith("cpu") or backend == "bitnet":
            return 0

        mid = model_id or self.config.model_id
        total_layers = MODEL_TOTAL_LAYERS.get(mid, 32)
        if self.config.n_gpu_layers is not None:
            return min(self.config.n_gpu_layers, total_layers)

        est = self.estimate_vram(mid)
        if est["fits"]:
            return total_layers

        weights_budget = max(256.0, self.config.vram_budget_mb - est["kv_cache_mb"] - est["overhead_mb"])
        fraction = max(0.0, min(1.0, weights_budget / est["weights_mb"]))
        return max(0, int(total_layers * fraction))
