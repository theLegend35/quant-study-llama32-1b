import openvino as ov, numpy as np, collections
core=ov.Core()
def sig(path):
    m=core.read_model(path); c=collections.Counter(); consts={}
    for op in m.get_ordered_ops():
        t=op.get_type_name()
        if t=="Constant":
            c["Const:"+str(op.get_output_element_type(0))]+=1
            consts[op.get_friendly_name()]=op.get_tensor_view().data.tobytes()
        else: c[t]+=1
    return c, consts
cg,kg=sig("models/ov-gptq-int4/openvino_model.xml")
cr,kr=sig("models/ov-rtn-int4/openvino_model.xml")
cx,kx=sig("models/ov-gptq-int4-l1down-rtn-int4/openvino_model.xml")
print("op/const counts equal to GPTQ:", cg==cx, " equal to RTN:", cr==cx, " n ops", sum(cx.values()))
named=[k for k in kx if "_openvino_orig_weight" in k]
diff_g=[k for k in named if kx[k]!=kg.get(k)]; diff_r=[k for k in named if kx[k]!=kr.get(k)]
print("weight/scale constants:", len(named))
print("differ from GPTQ:", diff_g)
print("identical to RTN for those:", all(kx[k]==kr[k] for k in diff_g), " n differing from RTN:", len(diff_r))
