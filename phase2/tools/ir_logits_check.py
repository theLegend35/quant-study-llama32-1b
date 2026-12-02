"""Pre-training base check 3 (see PREREGISTRATION_lora_gptq_awq.md): do HF models built from the extracted codes+scales
reproduce the OpenVINO IR's next-token predictions?

  # laptop, once per IR (writes a small reference json: token ids, top-1, per-token NLL, top-5):
  python ir_logits_check.py ir  --ir-dir models\\ov-gptq-int4 --tokenizer models\\fp16-src --out ref_gptq-int4.json
  # laptop (CPU, fp32) or Colab (T4, fp16), once per base; reads the weights file and the reference json:
  python ir_logits_check.py hf  --weights gptq-int4.npz --ref ref_gptq-int4.json --model models\\fp16-src --dtype float32 --device cpu

Note: the OpenVINO CPU plugin by default quantizes activations dynamically (int8, group 32) for weight-compressed models; this adds
about 0.024 nats of per-token NLL noise versus an FP32 HF model with identical weights (measured on the RTN IR: 0.0243 with the default,
0.0004 with DYNAMIC_QUANTIZATION_GROUP_SIZE=0). The reference therefore disables it.

Eight sequences: six passages with BOS and the first two again without BOS (the GPTQ defect only appears without BOS).
Pass criteria (pre-registered): top-1 agreement >= 98% over all positions, and mean |NLL_hf - NLL_ir| < 0.05 nats.
"""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASSAGES = [
 "The harbour town woke slowly that morning. Fishermen walked down the stone steps with coils of rope over their shoulders, and the smell of salt and diesel hung over the quay. A gull stood on a post and watched them work. By the time the sun cleared the hills, the first boats had already left, leaving long white lines on the water. In the bakery near the square, the owner pulled trays of bread from the oven and set them on the counter to cool. She had opened at five every day for thirty years, and she knew most of her customers by the sound of their footsteps. Today a stranger came in, carrying a heavy bag and a folded map, and asked whether anyone in the town still rented rooms by the week. She laughed and said that everyone did, but only in the summer, and that it was now the end of October. He bought two rolls anyway and sat by the window to read.",
 "A computer program is a list of instructions, but the interesting part is how those instructions are organised. A small program can be read from top to bottom, yet a large one is built from pieces that call each other, and the programmer must keep track of what each piece promises to do. Good names help, because a function called sort suggests an outcome rather than a method. Tests help too: they record what the author believed to be true, and they warn when a later change breaks that belief. When a bug appears, the useful question is not who wrote the line but which assumption was wrong. Often the answer is a number that was never meant to be negative, or a list that was assumed to contain at least one item. Finding such cases early is cheaper than finding them after the software has shipped to thousands of users.",
 "Photosynthesis is the process by which plants, algae and some bacteria convert light energy into chemical energy. In the leaves of a plant, chlorophyll absorbs mostly red and blue light and reflects green, which is why leaves look green. The absorbed energy drives a series of reactions that split water molecules, release oxygen and build sugar from carbon dioxide taken from the air. The sugar can be used immediately for growth, stored as starch in roots and seeds, or transported through the plant to where it is needed. Because almost all food chains begin with photosynthesis, changes in the amount of light, water or carbon dioxide can affect entire ecosystems. Farmers have long observed this in a practical way: a cloudy summer usually means a smaller harvest, even when there is plenty of rain.",
 "When the committee met on Tuesday, the first item on the agenda was the budget for the coming year. The treasurer explained that income from membership fees had fallen by about eight percent, while the cost of renting the hall had risen. Several members suggested reducing the number of events, but the chair pointed out that events were the main reason people joined in the first place. After a long discussion, it was agreed that the committee would ask for volunteers to run two of the four annual meetings, which would save the cost of hiring an outside organiser. The secretary was asked to write to every member before the end of the month, explaining the problem plainly and inviting suggestions. The meeting closed shortly after nine, and the minutes were circulated the next morning.",
 "To make a simple tomato sauce, start by heating a few spoonfuls of olive oil in a wide pan over medium heat. Add a chopped onion and a pinch of salt, and cook until the onion is soft and just beginning to turn golden, which takes about ten minutes. Stir in two cloves of garlic for another minute, then pour in a can of whole tomatoes, crushing them with the back of a spoon. Let the sauce simmer gently, stirring now and then, until it thickens and the oil begins to separate at the edges. Taste it, and add more salt or a small spoonful of sugar if the tomatoes are sharp. Finally, tear in some fresh basil and serve the sauce over pasta, with plenty of grated cheese on top.",
 "The first telephone exchanges were operated by hand. A caller lifted the receiver, and a lamp lit on a board in front of an operator, who plugged a cord into the right socket to connect the two lines. As cities grew, the boards grew with them, until a single room might hold hundreds of operators seated side by side. Automatic switching, in which the dialled digits moved mechanical selectors, replaced much of this work during the first half of the twentieth century, though small towns kept their manual exchanges for decades. Today the same task is done by software that routes data packets, and a voice call is only one of many kinds of traffic sharing the same wires and radio links.",
]
NOBOS = [0, 1]          # indices of passages that are also run without BOS
MAXTOK = 256

def build_inputs(tok):
    seqs = []
    for i, p in enumerate(PASSAGES):
        ids = tok(p, add_special_tokens=True)["input_ids"][:MAXTOK]
        assert ids[0] == tok.bos_token_id, "BOS expected"
        seqs.append(dict(name=f"p{i}_bos", ids=ids))
    for i in NOBOS:
        ids = tok(PASSAGES[i], add_special_tokens=False)["input_ids"][:MAXTOK]
        assert ids[0] != tok.bos_token_id
        seqs.append(dict(name=f"p{i}_nobos", ids=ids))
    return seqs

def summarize(logits, ids):
    """logits [T, V] float32 -> per-position top-1 id, NLL of the actual next token, top-5 ids/logprobs (positions 0..T-2)."""
    lg = logits[:-1].astype(np.float64); mx = lg.max(-1, keepdims=True)
    lp = lg - (mx + np.log(np.exp(lg - mx).sum(-1, keepdims=True)))
    tgt = np.array(ids[1:])
    nll = -lp[np.arange(len(tgt)), tgt]
    top5 = np.argsort(-lp, axis=-1)[:, :5]
    return dict(top1=top5[:, 0].tolist(), nll=nll.tolist(), top5=top5.tolist(),
                top5_lp=np.take_along_axis(lp, top5, axis=-1).tolist())

def run_ir(a):
    from transformers import AutoTokenizer
    from optimum.intel import OVModelForCausalLM
    tok = AutoTokenizer.from_pretrained(a.tokenizer)
    m = OVModelForCausalLM.from_pretrained(a.ir_dir, device="CPU", ov_config={"INFERENCE_PRECISION_HINT": "f32", "DYNAMIC_QUANTIZATION_GROUP_SIZE": "0"}, compile=True)
    import torch
    out = []
    for s in build_inputs(tok):
        ids = torch.tensor([s["ids"]])
        lg = m(input_ids=ids, attention_mask=torch.ones_like(ids)).logits[0].float().numpy()
        out.append(dict(name=s["name"], ids=s["ids"], **summarize(lg, s["ids"])))
        print(s["name"], "mean NLL", float(np.mean(out[-1]["nll"])), flush=True)
    json.dump(dict(ir_dir=a.ir_dir, maxtok=MAXTOK, seqs=out), open(a.out, "w"))
    print("wrote", a.out)

def run_hf(a):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    import ov_int4_io as io
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32, low_cpu_mem_usage=True)
    npz = np.load(a.weights)
    io.apply_weights_to_hf(model, npz)
    dt = getattr(torch, a.dtype)
    model.to(a.device).to(dt).eval()
    ref = json.load(open(a.ref))
    seqs = build_inputs(tok)
    rows, agree, tot, dn = [], 0, 0, []
    for s, r in zip(seqs, ref["seqs"]):
        assert s["ids"] == r["ids"], f"token ids differ for {s['name']} (tokenizer mismatch)"
        ids = torch.tensor([s["ids"]], device=a.device)
        with torch.no_grad():
            lg = model(input_ids=ids, attention_mask=torch.ones_like(ids)).logits[0].float().cpu().numpy()
        h = summarize(lg, s["ids"])
        ag = int(np.sum(np.array(h["top1"]) == np.array(r["top1"]))); n = len(h["top1"])
        d = np.abs(np.array(h["nll"]) - np.array(r["nll"]))
        agree += ag; tot += n; dn.append(d)
        rows.append(dict(seq=s["name"], top1_agree=ag / n, mean_abs_dnll=float(d.mean()), max_abs_dnll=float(d.max()),
                         mean_nll_hf=float(np.mean(h["nll"])), mean_nll_ir=float(np.mean(r["nll"]))))
        print(rows[-1], flush=True)
    dn = np.concatenate(dn)
    res = dict(weights=os.path.basename(a.weights), device=a.device, dtype=a.dtype, top1_agreement=agree / tot,
               mean_abs_dnll=float(dn.mean()), pass_top1=bool(agree / tot >= 0.98), pass_dnll=bool(dn.mean() < 0.05), per_seq=rows)
    res["PASS"] = res["pass_top1"] and res["pass_dnll"]
    print(json.dumps({k: v for k, v in res.items() if k != "per_seq"}))
    if a.out: json.dump(res, open(a.out, "w"), indent=1)
    return res

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("ir"); p.add_argument("--ir-dir", required=True); p.add_argument("--tokenizer", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("hf"); p.add_argument("--weights", required=True); p.add_argument("--ref", required=True); p.add_argument("--model", required=True)
    p.add_argument("--dtype", default="float32"); p.add_argument("--device", default="cpu"); p.add_argument("--out", default=None)
    a = ap.parse_args()
    run_ir(a) if a.mode == "ir" else run_hf(a)
