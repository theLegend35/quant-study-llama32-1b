"""Synthetic background load for the contention test. Usage: bgload.py <cpu|mem> <threads> <stopfile>
cpu: pure-Python integer loop (almost no memory traffic). mem: numpy copy between two 256 MiB buffers (DRAM-bandwidth bound)."""
import sys, os, time, multiprocessing as mp
def cpu(stop):
    x=0
    while not os.path.exists(stop):
        for i in range(200000): x=(x*1103515245+12345)&0xffffffff
def mem(stop):
    import numpy as np
    a=np.ones(32*2**20,dtype=np.float64); b=np.empty_like(a)
    while not os.path.exists(stop): np.copyto(b,a); np.copyto(a,b)
if __name__=="__main__":
    kind,n,stop=sys.argv[1],int(sys.argv[2]),sys.argv[3]
    ps=[mp.Process(target=cpu if kind=="cpu" else mem,args=(stop,)) for _ in range(n)]
    [p.start() for p in ps]; [p.join() for p in ps]
