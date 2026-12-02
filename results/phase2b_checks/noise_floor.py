import sys, json, numpy as np, torch
sys.path.insert(0, sys.argv[1])
import ir_logits_check as c
from transformers import AutoTokenizer, AutoModelForCausalLM
from optimum.intel import OVModelForCausalLM
tok = AutoTokenizer.from_pretrained("models/fp16-src")
hf = AutoModelForCausalLM.from_pretrained("models/fp16-src", dtype=torch.float32).eval()
seqs = c.build_inputs(tok)[:3]
res = {}
for hint in ["f32", "f16", "bf16"]:
    ov = OVModelForCausalLM.from_pretrained("models/ov-fp16", device="CPU", ov_config={"INFERENCE_PRECISION_HINT": hint}, compile=True)
    d = []
    for s in seqs:
        ids = torch.tensor([s["ids"]])
        with torch.no_grad(): a = hf(input_ids=ids).logits[0].float().numpy()
        b = ov(input_ids=ids, attention_mask=torch.ones_like(ids)).logits[0].float().numpy()
        na, nb = np.array(c.summarize(a, s["ids"])["nll"]), np.array(c.summarize(b, s["ids"])["nll"])
        d.append(np.abs(na - nb).mean())
    res[hint] = float(np.mean(d)); print("ov-fp16 IR (unquantized) vs HF fp32, hint", hint, "mean |dNLL| =", res[hint], flush=True)
json.dump(res, open("lora2/noise_floor_fp16_ir.json", "w"))
