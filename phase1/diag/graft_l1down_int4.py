# Build a pure-INT4 patched GPTQ IR: copy RTN INT4's packed int4 codes and FP16 group
# scales for layers.1.mlp.down_proj into the default GPTQ IR. Same format (int4_sym, g128),
# same graph; only the two Constant payloads of that one matrix change.
import openvino as ov, numpy as np, shutil, os
core=ov.Core(); dst="models/ov-gptq-int4-l1down-rtn-int4"
assert not os.path.exists(dst)
def find(m):
    for op in m.get_ordered_ops():
        if op.get_type_name()=="MatMul" and "layers.1.mlp.down_proj" in op.get_friendly_name(): return op
def consts(mm):
    mul = mm.input_value(1).get_node().input_value(0).get_node().input_value(0).get_node()
    assert mul.get_type_name()=="Multiply"
    cvt = mul.input_value(0).get_node(); w = cvt.input_value(0).get_node(); s = mul.input_value(1).get_node()
    assert cvt.get_type_name()=="Convert" and w.get_type_name()=="Constant" and s.get_type_name()=="Constant"
    return cvt, mul, w, s
def deq(mm):
    return list(core.compile_model(ov.Model([mm.input_value(1)],[]),"CPU").create_infer_request().infer({}).values())[0]
r=core.read_model("models/ov-rtn-int4/openvino_model.xml"); rm=find(r); _,_,rw,rs=consts(rm)
g=core.read_model("models/ov-gptq-int4/openvino_model.xml"); gm=find(g); gcvt,gmul,gw,gs=consts(gm)
def copy_const(src):
    t=src.get_tensor_view(); nt=ov.Tensor(t.get_element_type(), t.get_shape())
    np.copyto(nt.data, t.data); return ov.op.Constant(nt)
nw=copy_const(rw); ns=copy_const(rs)
nw.set_friendly_name(gw.get_friendly_name()); ns.set_friendly_name(gs.get_friendly_name())
gcvt.input(0).replace_source_output(nw.output(0)); gmul.input(1).replace_source_output(ns.output(0))
# check: patched matrix equals RTN dequantized weight bit for bit
a=deq(find(g)); b=deq(rm)
print("patched == RTN dequant:", a.dtype, a.shape, bool(np.array_equal(a,b)))
shutil.copytree("models/ov-gptq-int4", dst, ignore=shutil.ignore_patterns("openvino_model.xml","openvino_model.bin"))
ov.save_model(g, dst+"/openvino_model.xml", compress_to_fp16=False)
print("bin bytes", os.path.getsize(dst+"/openvino_model.bin"))
# compare with the FP16-constant patched IR used in the diagnosis
p=core.read_model("models/ov-gptq-int4-l1down-rtn/openvino_model.xml"); pm=find(p)
c=deq(pm); print("equals fp16-patched IR weight (as f32):", bool(np.array_equal(a.astype(np.float32), c.astype(np.float32))), "max diff", float(np.abs(a.astype(np.float32)-c.astype(np.float32)).max()))
