# Samsung Galaxy A27 (Termux ARM64) Experimental Kit

## Quick Start (3 Steps)

1. Install **Termux** (from F-Droid) on the Samsung Galaxy A27 and grant storage if transferring via USB/Wi-Fi.
2. Copy the `SDA` repository (or `git clone https://github.com/AryanChavan-1/SDA -b feat/icetti-2027-true-edge`) onto the phone.
3. Run the one-command experiment runner:
   ```bash
   bash benchmarks/termux_kit/setup_and_run_termux.sh http://<PC_LAN_IP>:8080/v1/chat/completions
   ```

## Generated Artifacts
- `benchmarks/results/exp_a_galaxy_a27_termux.json` (Exp A: PII latency, SQLite WAL + Markdown sync, `/proc/meminfo`, headless RSS)
- `benchmarks/results/exp_d_galaxy_a27_termux.json` (Exp D: Phone-to-bare-metal Wi-Fi offload & PII containment)
