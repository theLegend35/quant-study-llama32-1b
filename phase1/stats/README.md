# Phase 1 paired significance tests

`p1_paired.py` runs a stratified paired bootstrap (B = 10,000, seed 20261119) and exact McNemar tests on the six-task average and per task, with Holm correction over ten Phase 1 comparisons:

1–4. RTN INT8, RTN INT4, GPTQ INT4 and AWQ INT4, each versus FP16
5–7. AWQ vs RTN INT4, GPTQ vs RTN INT4, AWQ vs GPTQ
8–10. patched GPTQ INT4 vs RTN INT4, AWQ vs patched GPTQ INT4, patched vs unpatched GPTQ INT4

Comparisons 8–10 were added in `PREREGISTRATION_patched_gptq.md`, committed before the patched-model accuracy run started (the family was seven before that). "Patched GPTQ" is the GPTQ INT4 model with only `layers.1.mlp.down_proj` replaced by its RTN INT4 weights (`diag/patch_l1down.py`; laptop folder `models/ov-gptq-int4-l1down-rtn`). Patched GPTQ vs FP16 is reported under `secondary` and is outside the Holm family. Bootstrap indices are drawn once before any comparison, so the seven original differences, CIs and raw p-values are identical to the earlier seven-comparison run; only Holm-adjusted p-values changed. The method matches `stats/paired_bootstrap.py` from Phase 2.

`p1_paired_results.json` is the script output used in Appendix B. `p1_correctness.csv` is a compact per-question 0/1 table (19,965 questions: ARC-Challenge, ARC-Easy, HellaSwag, WinoGrande, BoolQ, PIQA) aligned by `doc_id` across the six models. Metrics match the paper: `acc_norm` for ARC-Challenge, ARC-Easy, HellaSwag and PIQA; `acc` for WinoGrande and BoolQ. These sample means reproduce Tables 2 and 3 exactly.

The raw lm-eval `--log_samples` logs (laptop, OpenVINO, batch size 1, seed 42; five models on 22–23 November 2026, patched GPTQ on 25 November 2026, folders `gptq-int4-l1down-rtn-full` and `gptq-int4-l1down-rtn-qa`) are not in this repository because of their size. With a zip or directory of `<model>-full` and `<model>-qa` folders you can regenerate the JSON and CSV with:

```
python p1_paired.py /path/to/p1_samples_dir_or_zip p1_paired_results.json p1_correctness.csv
```
