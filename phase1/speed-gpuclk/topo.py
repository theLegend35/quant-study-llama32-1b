import ctypes as C
k=C.windll.kernel32; n=C.c_ulong(0); k.GetLogicalProcessorInformationEx(0,None,C.byref(n)); buf=(C.c_byte*n.value)(); k.GetLogicalProcessorInformationEx(0,buf,C.byref(n))
off=0; res=[]
while off<n.value:
    rel=C.c_int.from_buffer(buf,off).value; size=C.c_ulong.from_buffer(buf,off+4).value
    flags=buf[off+8]; eff=buf[off+9]; mask=C.c_uint64.from_buffer(buf,off+8+24).value
    res.append((eff,[i for i in range(64) if mask>>i&1])); off+=size
print(res)
