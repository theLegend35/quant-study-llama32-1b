"""Positive control for the extraction pipeline: the RTN INT4 IR, extracted with extract_ov_int4.py, must equal the notebook's
existing fake-quantizer (phase2/lora_phase2.ipynb cells 5 and 11) applied to the source weights, tensor by tensor.
  python verify_rtn_control.py <rtn-int4-control.npz> <fp16-src dir> <path to lora_phase2.ipynb>"""
import sys, os, json, glob
import numpy as np, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov_int4_io as io
from safetensors import safe_open
npz = np.load(sys.argv[1]); nb = json.load(open(sys.argv[3]))
g = {"torch": torch, "nn": nn, "np": np, "DEVICE": "cpu"}
exec("".join(nb["cells"][5]["source"]), g); exec("".join(nb["cells"][11]["source"]), g)
src = {}
for f in glob.glob(os.path.join(sys.argv[2], "*.safetensors")):
    with safe_open(f, "pt") as sf:
        for k in sf.keys(): src[k] = sf.get_tensor(k)
n_eq = n = 0; bad = []
for key in io.quantized_keys(npz):
    if key == "lm_head.weight": continue
    w = src[key].float()
    if key == "model.embed_tokens.weight": mode, gs = "int8_asym", -1
    else: mode, gs = "int4_sym", 128
    ref = g["fake_quant_weight"](w, mode, gs, True).half()
    got = torch.from_numpy(io.dequant_key(npz, key))
    n += 1
    if torch.equal(ref, got): n_eq += 1
    else: bad.append((key, int((ref != got).sum()), float((ref.float() - got.float()).abs().max())))
print(f"RTN control: {n_eq}/{n} tensors identical to the notebook fake-quantizer", "BAD:" + str(bad[:5]) if bad else "")
