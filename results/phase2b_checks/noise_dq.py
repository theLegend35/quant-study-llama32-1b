import sys, json, numpy as np, torch
sys.path.insert(0, sys.argv[1])
import ir_logits_check as c, ov_int4_io as io
from transformers import AutoTokenizer, AutoModelForCausalLM
from optimum.intel import OVModelForCausalLM
tok = AutoTokenizer.from_pretrained("models/fp16-src")
hf = AutoModelForCausalLM.from_pretrained("models/fp16-src", dtype=torch.float32)
io.apply_weights_to_hf(hf, np.load("lora2/rtn-int4-control.npz")); hf.eval()
seqs = c.build_inputs(tok)[:3]
ref = [hf(input_ids=torch.tensor([s["ids"]])).logits[0].float().detach().numpy() for s in seqs]
res = {}
for name, cfg in [("default", {}), ("DQ_group_0", {"DYNAMIC_QUANTIZATION_GROUP_SIZE": "0"})]:
    ov = OVModelForCausalLM.from_pretrained("models/ov-rtn-int4", device="CPU", ov_config=cfg, compile=True)
    d = []
    for s, a in zip(seqs, ref):
        ids = torch.tensor([s["ids"]]); b = ov(input_ids=ids, attention_mask=torch.ones_like(ids)).logits[0].float().numpy()
        d.append(np.abs(np.array(c.summarize(a, s["ids"])["nll"]) - np.array(c.summarize(b, s["ids"])["nll"])).mean())
    res[name] = float(np.mean(d)); print("RTN INT4 IR vs HF(extracted weights), OV config", name, "mean |dNLL| =", res[name], flush=True)
json.dump(res, open("lora2/noise_floor_rtn_dq.json", "w"))
