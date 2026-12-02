# Phase 2b: LoRA on GPTQ, AWQ and patched-GPTQ INT4 (pre-registered, not yet run)

Pre-registration: `stats/PREREGISTRATION_lora_gptq_awq.md` (committed before any run). Results will go into the original paper.

## Files
- `tools/extract_ov_int4.py` : constant-folds integer codes + FP16 scales (+ zero points) out of an OpenVINO IR (laptop). Every tensor is checked bit for bit against the IR's own folded weight. Writes `<name>.npz` and `<name>.report.json`.
- `tools/ov_int4_io.py` : pack/unpack/dequantize; same file is inlined in the notebook.
- `tools/verify_rtn_control.py` : positive control, extracted RTN INT4 == the existing notebook fake-quantizer on all 113 tensors.
- `tools/ir_logits_check.py` : logits of the IR (laptop, CPU, OpenVINO dynamic activation quantization OFF) vs the HF model built from the extracted weights (`hf` mode; laptop CPU fp32 or Colab T4 fp16).
- `tools/make_phase2b_notebook.py` : builds `lora_phase2b_gptq_awq.ipynb` from `lora_phase2.ipynb` (training recipe cells copied verbatim).
- `lora_phase2b_gptq_awq.ipynb` : Colab notebook (T4). Run top to bottom. Uses the Colab secret `HF_TOKEN`; never paste a token.
- `results/phase2b_checks/` : extraction reports, laptop logits-check results, reference logits (small).

## Colab steps (for the user)
1. Upload `gptq-int4.npz`, `awq-int4.npz`, `gptq-int4-l1down-rtn.npz` (765 MB each), `MANIFEST.json`, `ref_gptq-int4.json`, `ref_awq-int4.json`, `ref_gptq-int4-l1down-rtn.json` to `MyDrive/quant-study-lora/weights2b/`.
2. Open `phase2/lora_phase2b_gptq_awq.ipynb` in Colab, runtime T4, secret `HF_TOKEN` enabled.
3. Run top to bottom. The logits check, sanity perplexity and 50-step smoke test must pass before the training cell; the notebook asserts this.
