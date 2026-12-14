"""Generate IEEE publication-grade vector PDF figures from Exp B & Exp C JSON results (x86 Host + Galaxy A27 5G)."""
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
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "font.family": "serif",
    "font.size": 8.0,
    "axes.labelsize": 8.0,
    "axes.titlesize": 8.5,
    "legend.fontsize": 7.0,
    "xtick.labelsize": 7.2,
    "ytick.labelsize": 7.2,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
})


def make_exp_b_figure():
    b_win = json.loads((RESULTS / "exp_b_windows_cpu_ollama.json").read_text(encoding="utf-8"))
    b_wsl = json.loads((RESULTS / "exp_b_wsl2_bitnet.json").read_text(encoding="utf-8"))
    b_phone = json.loads((RESULTS / "exp_b_galaxy_a27_5g.json").read_text(encoding="utf-8"))

    pc_curves = {c["model"]: c for c in b_win["curves"] + b_wsl["curves"]}
    ph_curves = {c["model"]: c for c in b_phone["curves"]}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.45), gridspec_kw={"width_ratios": [1.45, 1.05]})

    phone_styles = [
        ("qwen2.5:0.5b-phone", "Qwen2.5-0.5B (A27, INT4)", "#1f77b4", "o", "-"),
        ("qwen2.5:1.5b-phone", "Qwen2.5-1.5B (A27, INT4)", "#d62728", "s", "--"),
        ("bitnet-b1.58-2b4t-phone", "BitNet 2B4T (A27, W1.58A8)", "#2ca02c", "^", "-."),
    ]
    for key, label, color, marker, ls in phone_styles:
        c = ph_curves[key]
        iters = [pt["iter"] for pt in c["trace"]]
        tps = [pt["decode_tps"] for pt in c["trace"]]
        ax1.plot(iters, tps, label=label, color=color, marker=marker, markersize=3.0, linewidth=1.25, linestyle=ls)

    ax1.set_title("(a) Galaxy A27 5G 20-Iter CPU Curve (-t 4, -ngl 0)")
    ax1.set_xlabel("Warm Pipeline Iteration")
    ax1.set_ylabel("Decode Throughput (tok/s)")
    ax1.set_xticks([1, 5, 10, 15, 20])
    ax1.set_ylim(0, 46)
    ax1.legend(loc="center right", bbox_to_anchor=(0.98, 0.48), frameon=True, framealpha=0.95)

    groups = ["Qwen2.5\n0.5B", "Qwen2.5\n1.5B", "BitNet\n2B4T"]
    pc_tps = [
        pc_curves["qwen2.5:0.5b-cpu"]["mean_decode_tps"],
        pc_curves["qwen2.5:1.5b-cpu"]["mean_decode_tps"],
        pc_curves["bitnet-b1.58-2b4t"]["mean_decode_tps"],
    ]
    ph_tps = [
        ph_curves["qwen2.5:0.5b-phone"]["mean_decode_tps"],
        ph_curves["qwen2.5:1.5b-phone"]["mean_decode_tps"],
        ph_curves["bitnet-b1.58-2b4t-phone"]["mean_decode_tps"],
    ]
    x = [0, 1, 2]
    w = 0.34
    b1 = ax2.bar([i - w / 2 for i in x], pc_tps, width=w, label="x86 Host (28 W)", color="#7f7f7f", edgecolor="black", linewidth=0.5)
    b2 = ax2.bar([i + w / 2 for i in x], ph_tps, width=w, label="Galaxy A27 5G (5 W)", color="#1f77b4", edgecolor="black", linewidth=0.5)
    for bar, val in zip(b1, pc_tps):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 0.7, f"{val:.1f}", ha="center", va="bottom", fontsize=6.8)
    for bar, val in zip(b2, ph_tps):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 0.7, f"{val:.1f}", ha="center", va="bottom", fontsize=6.8)

    ax2.set_title("(b) Mean CPU Decode: x86 vs. Galaxy A27 5G")
    ax2.set_xticks(x)
    ax2.set_xticklabels(groups)
    ax2.set_ylabel("Mean Decode (tok/s)")
    ax2.set_ylim(0, 47)
    ax2.legend(loc="upper right", frameon=True, framealpha=0.92)

    plt.tight_layout(pad=0.55)
    out = FIGS / "fig_exp_b_thermal.pdf"
    fig.savefig(out, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


def make_exp_c_figure():
    c_win = json.loads((RESULTS / "exp_c_windows_cpu_ollama.json").read_text(encoding="utf-8"))
    c_wsl = json.loads((RESULTS / "exp_c_wsl2_bitnet.json").read_text(encoding="utf-8"))
    c_phone = json.loads((RESULTS / "exp_c_galaxy_a27_5g.json").read_text(encoding="utf-8"))

    pc_rows = {r["model"]: r for r in c_win["results"] + c_wsl["results"]}
    ph_rows = {r["model"]: r for r in c_phone["results"]}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.30), gridspec_kw={"width_ratios": [1.38, 1.0]})

    labels = ["Qwen2.5\n0.5B", "Qwen2.5\n1.5B", "BitNet\n2B4T"]
    models = ["qwen2.5:0.5b", "qwen2.5:1.5b", "bitnet-b1.58-2b4t"]
    raw_pc = [pc_rows[m]["strict_raw_pct"] for m in models]
    raw_ph = [ph_rows[m]["strict_raw_pct"] for m in models]
    rec_ph = [ph_rows[m]["seaf_recovered_pct"] for m in models]

    x = [0, 1, 2]
    w = 0.25
    b1 = ax1.bar([i - w for i in x], raw_pc, width=w, label="Raw Strict (x86)", color="#9e9e9e", edgecolor="black", linewidth=0.5)
    b2 = ax1.bar(x, raw_ph, width=w, label="Raw Strict (A27 5G)", color="#ff7f0e", edgecolor="black", linewidth=0.5)
    b3 = ax1.bar([i + w for i in x], rec_ph, width=w, label="GATE Schema Filter (Both)", color="#2ca02c", edgecolor="black", linewidth=0.5)

    for bars, vals in [(b1, raw_pc), (b2, raw_ph), (b3, rec_ph)]:
        for bar, val in zip(bars, vals):
            ax1.text(bar.get_x() + bar.get_width() / 2.0, val + 1.8, f"{val:.0f}%", ha="center", va="bottom", fontsize=6.6)

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Valid Tool Calls (%)")
    ax1.set_title("(a) 100-Prompt MCP Tool-Calling Reliability", pad=31)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, framealpha=0.95, fontsize=6.1)

    fb_pc = pc_rows["bitnet-b1.58-2b4t"]["failure_breakdown"]
    fb_ph = ph_rows["bitnet-b1.58-2b4t"]["failure_breakdown"]
    cats = ["JSON\nRecovery", "Unknown\nTool", "Type\nMismatch"]
    keys = ["json_recovery_error", "unknown_tool", "type_mismatch"]
    v_pc = [fb_pc.get(k, 0) for k in keys]
    v_ph = [fb_ph.get(k, 0) for k in keys]
    w2 = 0.34
    bx1 = ax2.bar([i - w2 / 2 for i in x], v_pc, width=w2, label="WSL2 x86", color="#d62728", edgecolor="black", linewidth=0.5)
    bx2 = ax2.bar([i + w2 / 2 for i in x], v_ph, width=w2, label="Galaxy A27 5G", color="#9467bd", edgecolor="black", linewidth=0.5)
    for bar, val in zip(bx1, v_pc):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 1.4, str(val), ha="center", va="bottom", fontsize=6.8)
    for bar, val in zip(bx2, v_ph):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 1.4, str(val), ha="center", va="bottom", fontsize=6.8)

    ax2.set_xticks(x)
    ax2.set_xticklabels(cats)
    ax2.set_ylim(0, 78)
    ax2.set_ylabel("Rejected Prompts (/100)")
    ax2.set_title("(b) BitNet 2B4T Gate Rejection Taxonomy")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=6.8)

    plt.tight_layout(pad=0.55)
    out = FIGS / "fig_exp_c_tool_calling.pdf"
    fig.savefig(out, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


if __name__ == "__main__":
    make_exp_b_figure()
    make_exp_c_figure()
