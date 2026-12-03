# Phase 2b: LoRA on GPTQ, AWQ and patched-GPTQ INT4 (pre-registered, not yet run)

Pre-registration: `stats/PREREGISTRATION_lora_gptq_awq.md` (committed before any run). Results will go into the original paper.

## Files
- `tools/extract_ov_int4.py` : constant-folds integer codes + FP16 scales (+ zero points) out of an OpenVINO IR (laptop). Every tensor is checked bit for bit against the IR's own folded weight. Writes `<name>.npz` and `<name>.report.json`.
- `tools/ov_int4_io.py` : pack/unpack/dequantize; same file is inlined in the notebook.
- `tools/verify_rtn_control.py` : positive control, extracted RTN INT4 == the existing notebook fake-quantizer on all 113 tensors.
- `tools/ir_logits_check.py` : logits of the IR (laptop, CPU, OpenVINO dynamic activation quantization OFF) vs the HF model built from the extracted weights (`hf` mode; laptop CPU fp32 or Colab T4 fp16).
- `tools/make_phase2b_notebook.py` : builds `lora_phase2b_gptq_awq.ipynb` from `lora_phase2.ipynb` (training recipe cells copied verbatim).
- `tools/reassemble_weights.py` and `tools/split_weights_for_drive.py` : split each `.npz` into ~100 MiB parts for a browser Drive upload, and reassemble them (used by the notebook).
- `lora_phase2b_gptq_awq.ipynb` : Colab notebook (T4). Run top to bottom. Uses the Colab secret `HF_TOKEN`; never paste a token.
- `results/phase2b_checks/` : extraction reports, laptop logits-check results, reference logits (small).

## Colab steps (for the user)
1. Upload **everything** in `C:\Users\dhruv\quant-study\lora2\UPLOAD_CHUNKS` to `MyDrive/quant-study-lora/weights2b/`: the `.npz.partNNN` chunks (~100 MiB each; 8 per base), `chunks_manifest.json`, `MANIFEST.json`, and `ref_gptq-int4.json`, `ref_awq-int4.json`, `ref_gptq-int4-l1down-rtn.json`. Do not upload the intact 730 MiB `.npz` files.
2. Open `phase2/lora_phase2b_gptq_awq.ipynb` in Colab, runtime T4, secret `HF_TOKEN` enabled.
3. Run top to bottom. Right after Drive is mounted, a cell reassembles each `.npz` onto `/content/weights2b/` and checks the SHA-256 against `MANIFEST.json`. If a chunk is missing, it lists the names and stops. The logits check, sanity perplexity and 50-step smoke test must pass before the training cell; the notebook asserts this.
