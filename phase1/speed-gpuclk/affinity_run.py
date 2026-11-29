"""Run speed_round.py with a fixed CPU affinity (inherited by OpenVINO threads). Usage: affinity_run.py <P|E|LPE|none> <model> <round> <pos>"""
import sys, psutil, runpy
SETS={"P":[0,1]+list(range(10,20)),"E":list(range(2,10)),"LPE":[20,21]}
k=sys.argv[1]
if k!="none": psutil.Process().cpu_affinity(SETS[k])
sys.argv=["speed_round.py"]+sys.argv[2:]
runpy.run_path("speed-gpuclk/speed_round.py", run_name="__main__")
