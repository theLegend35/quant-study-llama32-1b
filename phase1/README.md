# Phase 1 (laptop / OpenVINO)

The main Phase 1 compression, accuracy-evaluation and original speed scripts were run on the author's laptop and are **not in this repository yet**. They live at:

`C:\Users\dhruv\quant-study`

and will be added by the author (export/compression commands, the original `speed.py` protocol, OpenVINO IRs, and Phase 1 lm-eval logs).

What is included here, from copies already on the project box:

- `inspect_phase1.py` and `verify_phase1.py` — read-only checks of the laptop OpenVINO IRs (NNCF settings, and a bit-exact comparison of the notebook's fake-quantizer against the stored integer codes and scales). Point them at the laptop study root, e.g. `python inspect_phase1.py C:\Users\dhruv\quant-study`.
- `speed-lora/` — laptop scripts that measured unmerged LoRA adapters with OpenVINO GenAI on the Arc GPU (`speed_lora.py`, PowerShell drivers, and small reference checks). These expect models under `models/ov-*` and the seed-0 adapter under `lora-results/` on the laptop.
- `speed-results/` — raw JSON timing logs from the Phase 1 no-LoRA speed runs and the later unmerged-LoRA speed pass.
- `stats/` — paired bootstrap and McNemar tests on a later laptop re-run with per-question logs (`p1_paired.py`, `p1_paired_results.json`, and a compact per-question correctness CSV). The raw 46 MB sample-log zip is not in this repository.

Hardware used for Phase 1: Dell Inspiron, Intel Core Ultra 7 155H, Intel Arc integrated GPU, 16 GB RAM, Windows 11 (build 10.0.26300). The Arc GPU driver version was not recorded. See the top-level `requirements-laptop.txt` and the paper's Table 4.

## Laptop scripts and results (copied from C:\Users\dhruv\quant-study)

- `scripts/`: the run scripts (`run_full.ps1`, `run_ext.ps1`, `run_gptq_v2.ps1`, `run_pplsweep.ps1`, and `run_samples.ps1`, the Nov 2026 re-run with `--log_samples` used for the paired tests), the speed benchmarks (`speed.py`, `speed_lora.py`), and the sanity checks.
- `results/`: the lm-eval result JSONs for each OpenVINO model, plus the speed JSONs. The raw progress logs are left out.
- `diag/`: the INT4 GPTQ diagnosis scripts and notes (see `diag/FINDINGS.md`).
- `diag/graft_l1down_int4.py`, `graft_verify.py`, `graft_inspect.py` (+ logs): build and check the pure-INT4 patched GPTQ IR (GPTQ INT4 with `layers.1.mlp.down_proj` replaced by its RTN INT4 codes and scales; 765,067,477 bytes, same graph as RTN/GPTQ). `scripts/run_patched.ps1` ran the patched-model accuracy evaluation with `--log_samples`; `scripts/keep_awake2.ps1` keeps Windows awake during runs (it cannot block an explicit sleep request).
- `speed-repeat/`: the 25 Nov 2026 five-round speed repeat used for the paper's Table 4 (`speed_round.py`, driver `stage2.ps1`, one JSON and log per model and round, `status.txt`, and `speed_repeat_summary.json` from `paper/tools/speed_repeat_summary.py`). Order rotates each round and is reversed in even rounds; the pre-specified drop rule (system CPU > 30%) dropped nothing. Round 3 of RTN INT8 contains an application-requested sleep (19:58:57 to 23:16 local time) in its 29th timed run; see the paper's Appendix I.
- `speed-gpuclk/`: 28 Nov 2026 diagnostic round (same order and protocol as round 5 of `speed-repeat/`) with ~1 Hz telemetry (`telemetry.py`: Arc GPU actual/power-limited MHz and throttle reasons via the Intel driver's ControlLib.dll, CPU performance counters, GPU engine utilisation, AC/battery saver, power plan, EcoQoS), plus the contention test (`bgload.py`, rounds 7-11) and the affinity test (`affinity_run.py`, round 12; rounds 13-15 failed to load because the GPU could not allocate memory under memory pressure, see `low_vm_events.txt`). `analyze_all.py` produces `diag_summary.json`. The Nov 25 event log is summarised per minute (`events_nov25_minute_counts.csv`, `events_nov25_key.csv`); the raw export is not included. Not part of Table 4.
- `requirements-lock.txt`: the exact package versions in the laptop venv.

The models were exported with `optimum-cli export openvino` (see `scripts/run_gptq_v2.ps1` for an example). The OpenVINO model folders are not included.
