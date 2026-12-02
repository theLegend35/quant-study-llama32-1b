# Pre-registration: LoRA on GPTQ INT4, AWQ INT4 and patched-GPTQ INT4 (Phase 2b), Holm family 7 -> 15

Written 2026-12-01 20:36 CST (America/Chicago) and committed BEFORE any Phase 2b training run, evaluation run, or Colab check
on these models. No LoRA result and no Colab accuracy for GPTQ, AWQ or patched GPTQ existed when this was written.
All Phase 2b results go into the original paper (new section and tables), not a separate paper.
This is a benchmark extension, not a new method. QLoRA [8] is prior work; no novelty claim is made. No mixed precision.

## What is added (12 new cells)
Three new frozen bases, each with LoRA off (1 cell) and LoRA on (3 seeds):
- `gptq-int4`: the default NNCF 3.4.0 GPTQ INT4 IR (`models/ov-gptq-int4`, INT4_SYM g128, 128 WikiText-2 calibration samples).
- `awq-int4`: the NNCF 3.4.0 AWQ INT4 IR (`models/ov-awq-int4`).
- `gptq-int4-l1down-rtn`: `models/ov-gptq-int4-l1down-rtn-int4` (765,067,477 B), GPTQ with only `layers.1.mlp.down_proj` replaced by its RTN INT4 codes and scales (diagnostic base, as in Phase 1).
The existing nine LoRA runs and three no-LoRA cells (FP16, RTN INT8, RTN INT4) are NOT re-run and are NOT changed.

## Frozen base: how the weights are obtained
OpenVINO IRs cannot be trained. The integer codes and FP16 scales (and the INT8_ASYM zero points of the embedding / tied lm_head) are
constant-folded from the three IRs on the laptop (`phase2/tools/extract_ov_int4.py`), stored in compact files, and dequantized on Colab
(`code * scale`, `(code - zero_point) * scale`) into the same frozen FP16 fake-quant layout used for RTN. No GPTQ, AWQ or bitsandbytes
library is run on Colab, so the weight values are exactly the Phase 1 values. Non-quantized tensors (RMSNorm weights) come from the
Hugging Face checkpoint unless the IR value differs, in which case the IR value is used and the difference is reported.

## Fixed settings (identical to the existing Phase 2 recipe)
- Model `meta-llama/Llama-3.2-1B`; LoRA r = 16, alpha = 32, dropout 0.05, targets q_proj, k_proj, v_proj, o_proj, unmerged.
- One epoch on the fixed 5,000-example Dolly-15k subset (data seed 1234; 200 held out); max length 512; loss on response only; AdamW, lr 2e-4, cosine, 3% warm-up, effective batch 16 (4 x 4), clip 1.0, gradient checkpointing, FP16 autocast, LoRA in FP32.
- Training seeds 0, 1, 2 for every new base (the same seeds as the existing runs).
- Software: transformers 4.57.6, PEFT 0.21.2, lm-eval 0.4.13, PyTorch as in `requirements-colab.txt`, Colab T4.
- Evaluation: lm-eval HF backend, zero-shot, with BOS, six tasks and metrics unchanged: ARC-Challenge acc_norm, ARC-Easy acc_norm, HellaSwag acc_norm, PIQA acc_norm, WinoGrande acc, BoolQ acc; full test sets.
- **Evaluation batch size fixed at 11** for all 12 new cells (it reproduced the original saved RTN INT4 scores exactly). Per-question logs (`log_samples`) are saved in the same single pass; there is no separate first-run and re-score.
- The 12 new cells are all evaluated on the same Colab setup; the evaluation cells for the existing 12 models are reused as saved (their batch-size history is in Appendix B and unchanged).

## Checks that must pass before any LoRA training (pre-training base checks)
Reported whether they pass or not. If a check fails, training for that base does not start until the cause is found and written up.
1. Round trip: for each IR, the numpy dequantization of the extracted codes and scales equals the IR's own constant-folded weight bit for bit on at least 6 matrices (including `layers.1.mlp.down_proj` and one attention matrix) and the embedding.
2. The extracted weights are the intended models: the patched base differs from the GPTQ base only in `layers.1.mlp.down_proj` and equals RTN INT4 there; the GPTQ base shows the known column-2558 outlier.
3. Logits versus the IR on fixed prompts (`phase2/tools/ir_logits_check.py`; 8 prompts, with BOS and, for 2 of them, without BOS): the HF model built from the extracted weights must agree with the IR on at least 98% of next-token top-1 predictions and have mean absolute difference in per-token NLL below 0.05 nats. The same check is run on the RTN INT4 IR as a positive control. The check is run on the laptop (CPU, FP32) and again on Colab (T4, FP16) with the same reference file.
4. Colab no-LoRA task scores of each new base agree with its Phase 1 laptop (OpenVINO) task scores within 0.6 points on every task (the criterion used for the RTN bases). A miss is reported and explained, and does not by itself remove the base.
5. Colab WikiText-2 sanity perplexity (20 docs, 2048-token rolling windows) is reported for each new base next to the laptop value (GPTQ 423.7, AWQ 14.89, patched 14.86 on the full split). GPTQ's very high value without BOS is expected and is not a failure (Section 4.3 of the paper).
6. A 50-step smoke test per base (not counted, discarded) must show finite loss and gradients.

## Exclusion and rerun rule
- A run is excluded only if training produces non-finite loss or gradients, or the session crashes before the `DONE` file is written. Then it is rerun once with the same seed and settings, and the event is reported. A second failure is reported and the cell is analysed with the remaining seeds, flagged as such.
- No run is dropped or rerun because of its accuracy. No hyperparameter is changed after seeing results.
- An evaluation that crashes is rerun unchanged (batch size 11).

## Analysis plan
`stats/paired_bootstrap.py` is extended by appending the new cells and comparisons only; the resample indices are drawn first, in the same order, with the same generator, so the existing seven results are reproduced exactly. Method unchanged: stratified paired bootstrap over questions, B = 10,000, rng seed 20261119, percentile 95% CI, two-sided p with +1 smoothing; LoRA cells use the per-question share of the three seeds correct; exact McNemar as a secondary check (LoRA: largest p over the three seeds); six-task average; per-task tests uncorrected.

Holm family: the original seven plus these eight, 15 in total (the original "INT4+LoRA vs plain FP16" secondary row stays outside the family):
8. LoRA effect, GPTQ INT4 (gptq-int4+LoRA vs gptq-int4 no LoRA)
9. LoRA effect, AWQ INT4
10. LoRA effect, patched GPTQ INT4
11. GPTQ INT4 + LoRA vs RTN INT4 + LoRA
12. AWQ INT4 + LoRA vs RTN INT4 + LoRA
13. patched GPTQ INT4 + LoRA vs RTN INT4 + LoRA
14. patched GPTQ INT4 + LoRA vs GPTQ INT4 + LoRA (does the defect matter after LoRA)
15. AWQ INT4 + LoRA vs patched GPTQ INT4 + LoRA

The original seven are re-reported with Holm over all 15 (as was done for Phase 1, 7 to 10); the paper states that their conclusions are or are not changed.

## Descriptive only (outside the family, no correction)
- Each new base + LoRA vs FP16 + LoRA, and vs plain FP16.
- Colab no-LoRA new bases vs RTN INT4 no LoRA and vs each other; per-task differences.
- Interaction: whether the LoRA gain on GPTQ, AWQ or patched GPTQ differs from the LoRA gain on RTN INT4 (difference of differences).
- Share of the INT4 gap to FP16 closed by LoRA for each base; training and held-out loss; BoolQ yes-rate; seed spread.
- Training time, peak GPU memory.

## Expectations (non-binding, written to avoid hindsight)
LoRA should help every INT4 base (comparisons 8-10 positive). GPTQ and patched GPTQ should be close after LoRA, because the defect needs input without BOS and all training and evaluation prompts start with BOS; a null result for comparison 14 is a valid and reportable result. AWQ attention weights equal RTN's, so AWQ vs RTN differences with LoRA can come only from the MLP weights. None of these is a condition for reporting.

## Not part of this run
INT3, mixed precision, H4/H8, GPTQ/AWQ at INT8, other models, other ranks or learning rates. The HF token stays in the Colab secret `HF_TOKEN`; no token is stored in the repo.
