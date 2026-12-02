import numpy as np, sys
sys.path.insert(0, r"C:\Users\dhruv\Downloads\quant-study-llama32-1b\quant-study-llama32-1b\phase2\tools")
import ov_int4_io as io
L = {n: np.load(f"lora2/{n}.npz") for n in ["gptq-int4","awq-int4","gptq-int4-l1down-rtn","rtn-int4-control"]}
keys = io.quantized_keys(L["gptq-int4"]); print("n keys", len(keys), {n: len(io.quantized_keys(z)) for n,z in L.items()})
def same(a,b,k):
    return all(np.array_equal(L[a][k+"::"+s], L[b][k+"::"+s]) for s in ("codes","scale","meta") ) 
d = [k for k in keys if not same("gptq-int4","gptq-int4-l1down-rtn",k)]
print("patched vs gptq differing tensors:", d)
print("patched l1 down == RTN control:", same("gptq-int4-l1down-rtn","rtn-int4-control","model.layers.1.mlp.down_proj.weight"))
print("gptq l1 down == RTN:", same("gptq-int4","rtn-int4-control","model.layers.1.mlp.down_proj.weight"))
att = [k for k in keys if "self_attn" in k]
print("AWQ attention tensors identical to RTN:", sum(same("awq-int4","rtn-int4-control",k) for k in att), "/", len(att))
mlp = [k for k in keys if ".mlp." in k]
print("AWQ mlp tensors identical to RTN:", sum(same("awq-int4","rtn-int4-control",k) for k in mlp), "/", len(mlp))
print("GPTQ attention identical to RTN:", sum(same("gptq-int4","rtn-int4-control",k) for k in att), "/", len(att))
print("embed identical across all:", all(same(n,"rtn-int4-control","model.embed_tokens.weight") for n in L))
