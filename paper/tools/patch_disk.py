#!/usr/bin/env python3
"""Disk-size fix and MiB units (outside-review follow-up, step 1).

    python3 /workspace/paper/tools/patch_disk.py
    python3 /workspace/paper/build_paper.py

Written against archive/build_paper_pre_gptqfix.py. Changes no measurement.
- The old 'about 26%' INT4 ideal counted only the decoder linear layers (4.125/16 = 25.8%).
  With the INT8 embedding (262,668,288 of 1,235,814,400 weights = 21.25%, tied lm_head stored
  once) the ideal is 764.9 MB = 30.9% of FP16; measured openvino_model.bin is 765,067,477 B
  (30.95%). INT8 ideal 50.0%; measured 1,237,027,733 B (50.05%).
- All 'MB' figures in the paper are bytes / 2**20 (speed.py, speed_lora.py, disk sizes of
  openvino_model.bin), i.e. MiB. Relabel them.
"""
from pathlib import Path
import re

P = Path("/workspace/paper/build_paper.py")
src = P.read_text()

def rep(old, new, label, count=1):
    global src
    n = src.count(old)
    assert n == count, f"{label}: expected {count}, found {n}: {old[:90]}"
    src = src.replace(old, new)

# --- Section 4.2: disk size matched the ideal ---
rep("The realized gains are smaller than the bit-width ratios: size on disk fell to 50% of FP16 at INT8 and 31% at INT4 (ideal: 50% and about 26% including group scales), while peak memory fell only to 66% and 44–46%, as the process also holds components that do not shrink with weight precision, such as the KV cache, activations and runtime buffers.",
    "Size on disk matched the ideal: 50% of FP16 at INT8 and 31% at INT4. The INT4 ideal is about 31%, not the 26% that 4-bit codes plus FP16 group scales alone would give, because the INT8 embedding (stored once and shared with the tied output layer) holds 21% of the weights (Appendix I). Peak memory fell less than the bit width suggests, only to 66% and 44–46% of FP16, because the process also holds components that do not shrink with weight precision, such as the KV cache, activations and runtime buffers.",
    "4.2 disk sentence")

# --- H5 outcome ---
rep('["H5","Supported for peak memory and INT4 disk size; INT8 disk size was essentially ideal (50% of FP16)."],',
    '["H5","Partly supported. Supported for peak memory (66% and 44–46% of FP16). Not supported for disk size, which matched the ideal at both widths: 50.0% of FP16 at INT8 and 31.0% at INT4, against an ideal of 30.9% that includes the FP16 group scales and the INT8 embedding."],',
    "H5 outcome")

# --- Appendix H background: say what the arithmetic leaves out ---
rep("In practice, toolkits often keep embeddings and the output layer at a higher backup precision, so measured sizes differ from this arithmetic.",
    "In practice, toolkits often keep embeddings and the output layer at a higher backup precision, so measured sizes differ from this arithmetic. Here the INT4 files are 0.77 GB rather than 0.62 GB because the embedding (21% of the weights) stays at INT8 and every group of 128 weights carries an FP16 scale.",
    "App H background")

# --- Appendix I: metric definition + ideal-size derivation ---
rep('["Size on disk","Total bytes of OpenVINO model files (plus adapter, if any)","Measured once per version"],',
    '["Size on disk","Size of openvino_model.bin (the weights; tokenizer files excluded), in MiB (2²⁰ bytes)","Measured once per version"],',
    "metric def disk")
rep('["Peak memory","Peak working set of the inference process (psutil)","Includes GPU allocations, because the Arc GPU uses shared system RAM"],',
    '["Peak memory","Peak working set of the inference process (psutil), in MiB","Includes GPU allocations, because the Arc GPU uses shared system RAM"],',
    "metric def mem")
rep('],[1.4,2.5,2.6],cap="Efficiency metrics.")',
    '],[1.4,2.5,2.6],cap="Efficiency metrics. All memory and size figures in this paper are in MiB (2²⁰ = 1,048,576 bytes).")\n'
    'para("**Ideal size on disk.** Llama-3.2-1B has 1,235,814,400 weights: 973,078,528 in the 112 decoder linear layers, 262,668,288 in the embedding (21.25%; the output layer is tied to it and stored once) and 67,584 in the normalization layers. In FP16 that is 2,471.6 MB, and the measured FP16 openvino_model.bin is 2,471,629,135 bytes (2,357 MiB). At INT4 (4 bits plus one FP16 scale per 128 weights, 4.125 bits per weight) the decoder layers need 501.7 MB; the INT8_ASYM embedding with one FP16 scale and one 8-bit zero point per row needs 263.1 MB; the total ideal is 764.9 MB, or 30.9% of FP16. The measured INT4 file is 765,067,477 bytes (730 MiB; 30.95%). Counting the decoder layers alone would give 4.125/16 = 25.8%, which is the figure an earlier draft used. At INT8 (per-channel FP16 scales) the ideal is 1,236.9 MB (50.0%) and the measured file is 1,237,027,733 bytes (1,180 MiB; 50.05%).")',
    "App I ideal derivation")

# --- units: MB -> MiB everywhere in the source (all are bytes / 2**20) ---
before = len(re.findall(r"\bMB\b", src))
src = re.sub(r"\bMB\b", "MiB", src)
# Figure 1 axis: values were MiB/1000 labelled GB; use GiB
rep('axs[0].scatter(num(SPEED[m][2])/1000,a,', 'axs[0].scatter(num(SPEED[m][2])/1024,a,', "fig scatter")
rep('axs[0].annotate(m,(num(SPEED[m][2])/1000,a),', 'axs[0].annotate(m,(num(SPEED[m][2])/1024,a),', "fig annotate")
rep('axs[0].set_xlabel("Peak process memory (GB)"', 'axs[0].set_xlabel("Peak process memory (GiB)"', "fig xlabel")

assert "about 26%" not in src
P.write_text(src)
print(f"patched {P}; MB->MiB replacements: {before}; remaining MB: {len(re.findall(r'\\bMB\\b', src))}")
