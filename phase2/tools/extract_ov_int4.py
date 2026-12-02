"""Constant-fold the integer codes, FP16 scales (and zero points) out of an OpenVINO weight-compressed Llama IR.
Read-only on the IR. Writes <out>.npz (see ov_int4_io.py) and <out>.report.json.

  python extract_ov_int4.py <model_dir> <out_prefix> [--source <fp16-src dir with *.safetensors>]

Every extracted tensor is verified bit for bit: numpy dequantization (float16 arithmetic, as the IR does) must equal the IR's own
constant-folded weight. The report also gives, per tensor, the relative Frobenius error versus the source weights and, for
layers.1.mlp.down_proj, the norm of input column 2558's error (the known GPTQ defect column).
Based on phase1/diag/weight_err.py (MatMul-weight constant folding) and phase1/diag/graft_l1down_int4.py (Multiply/Convert/Constant walk).
"""
import sys, os, re, json, glob, hashlib, argparse
import numpy as np
import openvino as ov
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov_int4_io as io

ap = argparse.ArgumentParser()
ap.add_argument("model_dir"); ap.add_argument("out_prefix"); ap.add_argument("--source", default=None)
args = ap.parse_args()
core = ov.Core()
m = core.read_model(os.path.join(args.model_dir, "openvino_model.xml"))

def fold(out):
    cm = core.compile_model(ov.Model([out], [], "fold"), "CPU", {"INFERENCE_PRECISION_HINT": "f32"})
    return list(cm.create_infer_request().infer({}).values())[0]

def find_mul(out):
    n = out.get_node()
    for _ in range(8):
        if n.get_type_name() == "Multiply": return n
        n = n.input_value(0).get_node()
    raise RuntimeError("no Multiply found above weight output (not a quantized weight?)")

def parts(wout):
    """-> codes_out, zp_out or None, scale_out, mul_node for a quantized weight chain."""
    mul = find_mul(wout)
    a = mul.input_value(0)
    if a.get_node().get_type_name() == "Subtract":
        return a.get_node().input_value(0), a.get_node().input_value(1), mul.input_value(1), mul
    return a, None, mul.input_value(1), mul

def extract_one(wout):
    codes_o, zp_o, scale_o, mul = parts(wout)
    full = fold(wout)                                   # ground truth dequantized weight, as the IR computes it
    codes = np.asarray(fold(codes_o)).astype(np.float32)
    assert np.all(codes == np.round(codes)), "non-integer codes"
    ci = codes.astype(np.int16)
    scale = np.asarray(fold(scale_o))
    zp = np.asarray(fold(zp_o)) if zp_o is not None else None
    out_f, in_f = full.shape
    lo, hi = int(ci.min()), int(ci.max())
    if lo >= -8 and hi <= 7 and zp is None: bits, off = 4, 8
    elif lo >= 0 and hi <= 15 and zp is not None and in_f % 2 == 0 and hi <= 15: bits, off = 4, 0
    elif lo >= 0 and hi <= 255: bits, off = 8, 0
    elif lo >= -128 and hi <= 127: bits, off = 8, 128
    else: raise RuntimeError(f"unexpected code range {lo}..{hi}")
    G = scale.shape[1] if scale.ndim == 3 else 1
    scale16 = scale.reshape(out_f, G).astype(np.float16)
    assert np.array_equal(scale16.astype(scale.dtype), scale.reshape(out_f, G)), "scale not exactly FP16"
    gs = in_f // G if G > 1 else -1
    zp16 = None
    if zp is not None:
        zp16 = zp.reshape(out_f, G).astype(np.float16)
        assert np.array_equal(zp16.astype(zp.dtype), zp.reshape(out_f, G)), "zero point not exactly FP16"
    packed = io.pack_codes(ci.reshape(out_f, in_f), bits, off)
    back = io.unpack_codes(packed, bits, off, out_f * in_f)
    assert np.array_equal(back, ci.reshape(-1)), "pack/unpack mismatch"
    deq = io.dequant_np(back, scale16, zp16, out_f, in_f)
    exact = bool(np.array_equal(deq.astype(np.float32), np.asarray(full).astype(np.float32)))
    return dict(packed=packed, scale=scale16, zp=zp16, meta=np.array([bits, off, out_f, in_f, gs], np.int64),
                full=np.asarray(full), exact=exact, bits=bits, kind="asym" if zp is not None else "sym", gs=gs,
                ir_weight_dtype=str(np.asarray(full).dtype), code_range=[lo, hi])

targets = {}   # hf_key -> weight output
tied_note = {}
for op in m.get_ordered_ops():
    t = op.get_type_name(); nm = op.get_friendly_name()
    mm = re.search(r"layers\.(\d+)\.(self_attn|mlp)\.(\w+_proj)", nm)
    if t == "MatMul" and mm:
        key = f"model.layers.{mm.group(1)}.{mm.group(2)}.{mm.group(3)}.weight"
        assert key not in targets, key
        w = op.input_value(1)
        if op.get_attributes().get("transpose_b") is False: raise RuntimeError("transpose_b False not handled for " + key)
        targets[key] = w
    elif t == "MatMul" and re.search(r"(^|[._/])lm_head([._/]|$)", nm):
        targets["lm_head.weight"] = op.input_value(1)
    elif t == "Gather" and "embed_tokens" in nm:
        targets["model.embed_tokens.weight"] = op.input_value(0)
print("targets:", len(targets), "decoder linears:", sum(1 for k in targets if k.startswith("model.layers")),
      "| embed:", "model.embed_tokens.weight" in targets, "| lm_head:", "lm_head.weight" in targets, flush=True)
assert sum(1 for k in targets if k.startswith("model.layers")) == 112, "expected 112 decoder linears"

src = {}
if args.source:
    from safetensors import safe_open
    for f in glob.glob(os.path.join(args.source, "*.safetensors")):
        with safe_open(f, "pt") as sf:
            for k in sf.keys(): src[k] = sf.get_tensor(k)

arrays, report = {}, dict(model_dir=args.model_dir, tensors={}, norms={})
for i, (key, w) in enumerate(sorted(targets.items())):
    e = extract_one(w)
    arrays[key + "::codes"] = e["packed"]; arrays[key + "::scale"] = e["scale"]; arrays[key + "::meta"] = e["meta"]
    if e["zp"] is not None: arrays[key + "::zp"] = e["zp"]
    r = dict(shape=[int(e["meta"][2]), int(e["meta"][3])], bits=e["bits"], kind=e["kind"], group_size=e["gs"],
             code_range=e["code_range"], roundtrip_bit_exact=e["exact"], ir_weight_dtype=e["ir_weight_dtype"])
    if key in src or (key == "lm_head.weight" and "model.embed_tokens.weight" in src):
        ref = src.get(key, src.get("model.embed_tokens.weight")).float().numpy()
        wf = e["full"].astype(np.float32)
        if ref.shape == wf.shape:
            r["rel_err_vs_source"] = float(np.linalg.norm(wf - ref) / np.linalg.norm(ref))
            r["max_abs_err_vs_source"] = float(np.abs(wf - ref).max())
            if key == "model.layers.1.mlp.down_proj.weight":
                r["col2558_err_norm"] = float(np.linalg.norm(wf[:, 2558] - ref[:, 2558]))
                ce = np.linalg.norm(wf - ref, axis=0); r["worst_col"] = int(ce.argmax()); r["worst_col_err_norm"] = float(ce.max())
    report["tensors"][key] = r
    if not e["exact"]: print("ROUNDTRIP MISMATCH", key, flush=True)
    if i % 20 == 0: print(f"  {i+1}/{len(targets)} {key} exact={e['exact']}", flush=True)

# tied embedding / lm_head: same bytes?
if "lm_head.weight" in targets and "model.embed_tokens.weight" in targets:
    same = all(np.array_equal(arrays["lm_head.weight::" + s], arrays["model.embed_tokens.weight::" + s]) for s in ("codes", "scale", "meta", "zp") if "lm_head.weight::" + s in arrays)
    report["lm_head_equals_embedding"] = bool(same)
    if same:   # tied in HF: store the matrix once (apply_weights_to_hf needs only the embedding)
        for s_ in ("codes", "scale", "meta", "zp"): arrays.pop("lm_head.weight::" + s_, None)
        report["lm_head_stored_separately"] = False
    if not same: print("WARNING: lm_head differs from embedding in the IR; HF tie must be broken for this base", flush=True)

# RMSNorm constants (IR may fold AWQ scales into norms): compare with source, store only where they differ by more than fp16 rounding
for op in m.get_ordered_ops():
    nm = op.get_friendly_name()
    mm = re.search(r"layers\.(\d+)\.(input_layernorm|post_attention_layernorm)/aten::mul/Multiply_1$", nm) or \
         re.search(r"(model\.norm)/aten::mul/Multiply_1$", nm)
    if op.get_type_name() == "Multiply" and mm:
        key = (f"model.layers.{mm.group(1)}.{mm.group(2)}.weight" if mm.lastindex == 2 else "model.norm.weight")
        cands = [op.input_value(j) for j in range(2) if op.input_value(j).get_node().get_type_name() in ("Constant", "Convert")]
        if not cands: continue
        w = np.asarray(fold(cands[0])).astype(np.float32).reshape(-1)
        if key in src:
            ref = src[key].float().numpy().reshape(-1)
            diff = float(np.abs(w - ref).max()); rel = float(np.abs(w - ref).max() / (np.abs(ref).max() + 1e-12))
            # bf16 source -> fp16 IR: anything within fp16 rounding of the bf16 value is "same"
            same = bool(np.allclose(w, ref.astype(np.float16).astype(np.float32), rtol=0, atol=1e-3 * max(1.0, float(np.abs(ref).max()))))
            report["norms"][key] = dict(max_abs_diff=diff, rel_to_max=rel, same_as_source=same)
            if not same: arrays["norm::" + key] = w
        else:
            report["norms"][key] = dict(note="no source given")
report["n_norms_checked"] = len(report["norms"])
report["n_norms_stored_because_different"] = sum(1 for k in arrays if k.startswith("norm::"))
report["all_roundtrips_bit_exact"] = all(t["roundtrip_bit_exact"] for t in report["tensors"].values())

out_npz = args.out_prefix + ".npz"
np.savez(out_npz, **arrays)
report["npz_bytes"] = os.path.getsize(out_npz)
h = hashlib.sha256()
with open(out_npz, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 24), b""): h.update(chunk)
report["npz_sha256"] = h.hexdigest()
json.dump(report, open(args.out_prefix + ".report.json", "w"), indent=1)
print("wrote", out_npz, report["npz_bytes"], "bytes; all round trips exact:", report["all_roundtrips_bit_exact"],
      "| norms stored:", report["n_norms_stored_because_different"], "of", report["n_norms_checked"], flush=True)
