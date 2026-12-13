"""
seaf_agent.sycl_adapter — Hardware SYCL/CUDA/CPU/NPU Offloading Adapter (SEAF Pillar 4).
Shares consolidated quantization & model tables from hardware_adapter.py and dynamically
calculates optimal --n-gpu-layers for llama-server (with -ngl 0 guard on Android/CPU-only).
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional

from seaf_agent.config import VRAM_BUDGET_MB, QUANTIZATION_PROFILE, BASE_CONTEXT_WINDOW
from seaf_agent.hardware_adapter import (
    EdgeHardwareAdapter,
    HardwareAdapterConfig,
    MODEL_FP16_GB,
    MODEL_TOTAL_LAYERS,
    QUANT_PROFILES,
    detect_edge_backend,
)


@dataclass
class SYCLAdapterConfig:
    model_id: str = "qwen2.5-coder:7b"
    gguf_path: str = "./models/qwen2.5-coder-7b-Q4_K_M.gguf"
    vram_budget_mb: int = VRAM_BUDGET_MB
    quantization_profile: str = QUANTIZATION_PROFILE
    ctx_size: int = BASE_CONTEXT_WINDOW
    n_gpu_layers: Optional[int] = None  # None = calculate dynamically
    backend: str = "auto"               # auto | sycl | cuda | cpu | cpu-android-no-gpu
    host: str = "127.0.0.1"
    port: int = 8080
    extra_args: List[str] = field(default_factory=list)


class SYCLHardwareAdapter:
    def __init__(self, config: Optional[SYCLAdapterConfig] = None):
        self.config = config or SYCLAdapterConfig()
        self._delegate = EdgeHardwareAdapter(
            HardwareAdapterConfig(
                model_id=self.config.model_id,
                vram_budget_mb=self.config.vram_budget_mb,
                quantization_profile=self.config.quantization_profile,
                ctx_size=self.config.ctx_size,
                n_gpu_layers=self.config.n_gpu_layers,
                backend=self.config.backend,
            )
        )

    def estimate_memory_mb(self) -> Dict[str, Any]:
        """Calculates memory requirements: weights + KV-cache + overhead."""
        est = self._delegate.estimate_vram()
        est["total_mb"] = est["total_estimated_mb"]
        return est

    def compute_n_gpu_layers(self) -> int:
        """Determines optimal GPU layers (0 on mobile Android/CPU-only)."""
        return self._delegate.compute_max_gpu_layers()

    def build_command(self) -> List[str]:
        """Builds llama-server invocation with safe GPU/CPU layer offloading."""
        n_layers = self.compute_n_gpu_layers()
        cmd = [
            "llama-server",
            "-m", self.config.gguf_path,
            "-c", str(self.config.ctx_size),
            "--n-gpu-layers", str(n_layers),
            "--host", self.config.host,
            "--port", str(self.config.port),
        ]
        cmd.extend(self.config.extra_args)
        return cmd
