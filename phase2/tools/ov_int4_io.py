"""Compact storage + dequantization of the integer codes and FP16 scales folded out of an OpenVINO weight-compressed IR.

Used by extract_ov_int4.py (laptop), ir_logits_check.py and the Phase 2b Colab notebook, so there is one definition.
Only numpy is needed for pack/unpack/dequant_np; torch is imported lazily by the HF helpers.

File layout (one .npz per model, uncompressed):
  <hf_key>::codes   uint8   packed codes (two 4-bit codes per byte when bits == 4; one per byte when bits == 8)
  <hf_key>::scale   float16 [out, G]  (G = in/group_size, or 1 for per-channel)
  <hf_key>::zp      float16 [out, G]  (only for asymmetric tensors)
  <hf_key>::meta    int64   [bits, offset, out, in, group_size(-1 = per channel)]
  norm::<hf_key>    float32 RMSNorm weights taken from the IR, stored ONLY where they differ from the HF checkpoint by more than FP16 rounding
Stored code = true_code + offset (offset 8 for signed INT4, 0 for unsigned).
"""
import numpy as np

def pack_codes(codes, bits, offset):
    """codes: integer array [out, in] with values in the true code range. Returns flat uint8."""
    c = (codes.astype(np.int16) + offset)
    if bits == 4:
        assert c.min() >= 0 and c.max() <= 15, (c.min(), c.max())
        f = c.reshape(-1).astype(np.uint8)
        assert f.size % 2 == 0
        return (f[0::2] | (f[1::2] << 4)).astype(np.uint8)
    assert bits == 8 and c.min() >= 0 and c.max() <= 255, (c.min(), c.max())
    return c.reshape(-1).astype(np.uint8)

def unpack_codes(packed, bits, offset, n):
    """Inverse of pack_codes. Returns int16 array of length n (true codes)."""
    if bits == 4:
        out = np.empty(packed.size * 2, np.uint8)
        out[0::2] = packed & 0x0F
        out[1::2] = packed >> 4
        out = out[:n]
    else:
        out = packed[:n]
    return out.astype(np.int16) - offset

def dequant_np(codes_flat, scale, zp, out_f, in_f):
    """Exactly the OpenVINO graph: Convert(codes)->f16, [Subtract zp (f16)], Multiply scale (f16). Returns float16 [out, in]."""
    G = scale.shape[1]
    c = codes_flat.reshape(out_f, G, in_f // G).astype(np.float16)
    if zp is not None:
        c = c - zp.astype(np.float16).reshape(out_f, G, 1)
    w = c * scale.astype(np.float16).reshape(out_f, G, 1)
    return w.reshape(out_f, in_f)

def load_entry(npz, key):
    bits, offset, out_f, in_f, gs = [int(x) for x in npz[key + "::meta"]]
    codes = unpack_codes(npz[key + "::codes"], bits, offset, out_f * in_f)
    scale = npz[key + "::scale"]
    zp = npz[key + "::zp"] if (key + "::zp") in npz.files else None
    return codes, scale, zp, out_f, in_f

def quantized_keys(npz):
    return sorted(k[:-len("::meta")] for k in npz.files if k.endswith("::meta"))

def dequant_key(npz, key):
    codes, scale, zp, out_f, in_f = load_entry(npz, key)
    return dequant_np(codes, scale, zp, out_f, in_f)

def apply_weights_to_hf(model, npz, use_norms=True, verbose=True):
    """In place on a fp32 HF Llama model: every quantized tensor <- dequantized weights (computed in fp16 exactly as the IR,
    then widened). A stored lm_head (only when it differs from the embedding) must not be tied. Returns a list of what was set."""
    import torch
    sd = dict(model.named_parameters())
    done = []
    with torch.no_grad():
        for key in quantized_keys(npz):
            w = torch.from_numpy(dequant_key(npz, key).astype(np.float32))
            name = key
            if name == "lm_head.weight" and model.lm_head.weight is model.model.embed_tokens.weight:
                if not (("model.embed_tokens.weight::meta") in npz.files and np.array_equal(dequant_key(npz, "model.embed_tokens.weight"), dequant_key(npz, key))):
                    raise RuntimeError("npz stores an lm_head that differs from the embedding but the HF model ties them; untie first")
                done.append((key, "tied-skip")); continue
            p = sd[name]
            assert tuple(p.shape) == tuple(w.shape), (name, p.shape, w.shape)
            p.data.copy_(w.to(p.device, p.dtype)); done.append((key, "set"))
        if use_norms:
            for k in npz.files:
                if k.startswith("norm::"):
                    name = k[len("norm::"):]
                    p = sd[name]; p.data.copy_(torch.from_numpy(npz[k]).to(p.device, p.dtype)); done.append((name, "norm"))
    if verbose: print(f"applied {sum(1 for _, s in done if s == 'set')} quantized tensors, "
                      f"{sum(1 for _, s in done if s == 'norm')} norms, {sum(1 for _, s in done if s == 'tied-skip')} tied-skip")
    return done
