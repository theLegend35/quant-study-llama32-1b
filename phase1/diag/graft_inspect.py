import openvino as ov, numpy as np
core=ov.Core()
def find(m):
    for op in m.get_ordered_ops():
        if op.get_type_name()=="MatMul" and "layers.1.mlp.down_proj" in op.get_friendly_name(): return op
def sub(node, depth=0, out=None):
    if out is None: out=[]
    out.append((depth, node.get_type_name(), str(node.get_output_element_type(0)), list(node.get_output_partial_shape(0).to_shape()) if node.get_output_partial_shape(0).is_static else None, node.get_friendly_name()))
    for i in range(node.get_input_size()):
        sub(node.input_value(i).get_node(), depth+1, out)
    return out
for n in ["ov-rtn-int4","ov-gptq-int4"]:
    m=core.read_model(f"models/{n}/openvino_model.xml"); mm=find(m)
    print("==",n, mm.get_friendly_name())
    for r in sub(mm.input_value(1).get_node()): print("  "*r[0], r[1:])
