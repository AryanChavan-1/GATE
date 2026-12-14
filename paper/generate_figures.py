"""Generate IEEE publication-grade vector PDF figures from Exp B & Exp C JSON results."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results"
FIGS = Path(__file__).resolve().parent / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.labelsize": 8.5,
    "axes.titlesize": 9.0,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
})


def make_exp_b_figure():
    b_ollama = json.loads((RESULTS / "exp_b_windows_cpu_ollama.json").read_text(encoding="utf-8"))
    b_bitnet = json.loads((RESULTS / "exp_b_wsl2_bitnet.json").read_text(encoding="utf-8"))
    curves = b_ollama["curves"] + b_bitnet["curves"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.35), gridspec_kw={"width_ratios": [1.55, 1.0]})

    styles = {
        "qwen2.5:0.5b-cpu": {"label": "Qwen2.5-0.5B (INT4 CPU)", "color": "#1f77b4", "marker": "o", "ls": "-"},
        "qwen2.5:1.5b-cpu": {"label": "Qwen2.5-1.5B (INT4 CPU)", "color": "#d62728", "marker": "s", "ls": "--"},
        "bitnet-b1.58-2b4t": {"label": "BitNet b1.58 2B4T (W1.58A8)", "color": "#2ca02c", "marker": "^", "ls": "-"},
    }

    for c in curves:
        st = styles[c["model"]]
        iters = [pt["iter"] for pt in c["trace"]]
        tps = [pt["decode_tps"] for pt in c["trace"]]
        ax1.plot(iters, tps, label=st["label"], color=st["color"], marker=st["marker"], markersize=3.2, linewidth=1.3, linestyle=st["ls"])

    ax1.set_title("(a) 20-Iteration Sustained CPU Decode Curve")
    ax1.set_xlabel("Warm Pipeline Iteration")
    ax1.set_ylabel("Decode Throughput (tok/s)")
    ax1.set_xticks([1, 5, 10, 15, 20])
    ax1.set_ylim(0, 34)
    ax1.legend(loc="upper right", frameon=True, framealpha=0.9)

    names = ["Qwen2.5\n0.5B", "Qwen2.5\n1.5B", "BitNet\n2B4T"]
    energies = [c["est_energy_mj_per_mtok"] for c in curves]
    colors = ["#1f77b4", "#d62728", "#2ca02c"]
    bars = ax2.bar(names, energies, color=colors, width=0.52, edgecolor="black", linewidth=0.6)
    for bar, val in zip(bars, energies):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 0.1, f"{val:.2f}", ha="center", va="bottom", fontsize=7.5)
    ax2.set_title("(b) Est. Energy per Token (MJ/Mtok)")
    ax2.set_ylabel("MJ / Mtok (28W TDP)")
    ax2.set_ylim(0, 4.4)

    plt.tight_layout(pad=0.6)
    out = FIGS / "fig_exp_b_thermal.pdf"
    fig.savefig(out, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


def make_exp_c_figure():
    c_ollama = json.loads((RESULTS / "exp_c_windows_cpu_ollama.json").read_text(encoding="utf-8"))
    c_bitnet = json.loads((RESULTS / "exp_c_wsl2_bitnet.json").read_text(encoding="utf-8"))
    rows = c_ollama["results"] + c_bitnet["results"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.25), gridspec_kw={"width_ratios": [1.3, 1.0]})

    labels = ["Qwen2.5\n0.5B", "Qwen2.5\n1.5B", "BitNet\nb1.58 2B4T"]
    strict_vals = [r["strict_raw_pct"] for r in rows]
    recov_vals = [r["seaf_recovered_pct"] for r in rows]

    x = [0, 1, 2]
    w = 0.34
    b1 = ax1.bar([i - w / 2 for i in x], strict_vals, width=w, label="Raw Strict JSON", color="#7f7f7f", edgecolor="black", linewidth=0.6)
    b2 = ax1.bar([i + w / 2 for i in x], recov_vals, width=w, label="SEAF Recovery + Schema Gate", color="#2ca02c", edgecolor="black", linewidth=0.6)

    for bar, val in zip(b1, strict_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2.0, val + 2.0, f"{val:.0f}%", ha="center", va="bottom", fontsize=7.2)
    for bar, val in zip(b2, recov_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2.0, val + 2.0, f"{val:.0f}%", ha="center", va="bottom", fontsize=7.2)

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Valid Tool Calls (%)")
    ax1.set_title("(a) 100-Prompt MCP Tool-Calling Pass Rate")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.9)

    bitnet_fb = rows[2]["failure_breakdown"]
    cats = ["JSON\nRecovery", "Unknown\nTool", "Type\nMismatch"]
    counts = [bitnet_fb.get("json_recovery_error", 0), bitnet_fb.get("unknown_tool", 0), bitnet_fb.get("type_mismatch", 0)]
    fb_bars = ax2.bar(cats, counts, color=["#d62728", "#ff7f0e", "#9467bd"], width=0.52, edgecolor="black", linewidth=0.6)
    for bar, val in zip(fb_bars, counts):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 1.5, str(val), ha="center", va="bottom", fontsize=7.5)
    ax2.set_ylim(0, 72)
    ax2.set_ylabel("Rejected Prompts (/100)")
    ax2.set_title("(b) BitNet 2B4T Gate Rejection Taxonomy")

    plt.tight_layout(pad=0.6)
    out = FIGS / "fig_exp_c_tool_calling.pdf"
    fig.savefig(out, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


if __name__ == "__main__":
    make_exp_b_figure()
    make_exp_c_figure()
