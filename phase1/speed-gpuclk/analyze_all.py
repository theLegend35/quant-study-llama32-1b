"""Summarise every diagnostic cell (rounds 6-15) against its telemetry file. Usage: analyze_all.py <dir> [out.json]"""
import json,csv,glob,sys,statistics as st,datetime as dt
d=sys.argv[1]
def load(fn):
    t=[r for r in csv.DictReader(l for l in open(fn) if not l.startswith("#"))]
    for r in t: r["_t"]=dt.datetime.fromisoformat(r["time"]).timestamp()
    return t
TEL={"r6":load(f"{d}/telemetry_r6.csv"),"repro":load(f"{d}/telemetry_repro.csv"),"aff":load(f"{d}/telemetry_aff.csv")}
LAB={7:"baseline",8:"+2 CPU-only threads",9:"+2 DRAM-copy threads",11:"baseline (after r10 crash)",12:"pinned to P-cores"}
f=lambda x: float(x) if x not in ("",None) else None
res=[]
for fn in sorted(glob.glob(f"{d}/speed-*-r*.json")):
    j=json.load(open(fn)); r=j["round"]; tel=TEL["r6" if r==6 else ("repro" if r<=11 else "aff")]
    t=j["run_end_unix"]; w=[x for x in tel if t[4]<=x["_t"]<=t[-1]]
    m=lambda k: round(st.median([f(x[k]) for x in w if f(x[k]) is not None]),1)
    thr=[int(float(x["gpu_throttle_reasons"] or 0)) for x in w]
    res.append(dict(round=r,model=j["model"],condition=LAB.get(r,"normal round"),tps=round(j["tok_per_s_median"],2),cpu_sys=j["cpu_sys_pct_during"],
      gpu_mhz=m("gpu_mhz_actual"),gpu_tdp_mhz=m("gpu_mhz_tdp"),gpu_power_w=m("tel_gpu_power_W"),pct_any_throttle=round(100*sum(1 for x in thr if x)/len(thr)),
      pct_thermal=round(100*sum(1 for x in thr if x&8)/len(thr)),pct_pl1_pl2=round(100*sum(1 for x in thr if x&3)/len(thr)),cpu_perf=m("cpu_perf_pct"),
      ac=sorted({x["ac_online"] for x in w}),saver=sorted({x["battery_saver"] for x in w}),scheme=sorted({x["power_scheme"] for x in w}),ecoqos=sorted({x["speed_ecoqos_ctrl/state"] for x in w})))
for x in sorted(res,key=lambda x:(x["round"],x["model"])): print(x)
if len(sys.argv)>2: json.dump(res,open(sys.argv[2],"w"),indent=1)
