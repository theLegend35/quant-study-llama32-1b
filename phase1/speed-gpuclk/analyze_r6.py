"""Per-cell telemetry summary for the GPU-clock diagnostic round (speed-gpuclk).
Usage: analyze_r6.py <dir> [out.json]. Window = timed runs only (end of warm-up run 5 to end of run 35)."""
import json,csv,glob,sys,statistics as st,datetime as dt,os
d=sys.argv[1]; out=sys.argv[2] if len(sys.argv)>2 else None
tel=[r for r in csv.DictReader(l for l in open(f"{d}/telemetry_r6.csv") if not l.startswith("#"))]
for r in tel: r["_t"]=dt.datetime.fromisoformat(r["time"]).timestamp()
def f(x):
    try: return float(x)
    except: return None
res={}
for fn in sorted(glob.glob(f"{d}/speed-*-r6.json")):
    j=json.load(open(fn)); t=j["run_end_unix"]; a,b=t[4],t[-1]
    w=[r for r in tel if a<=r["_t"]<=b]
    busy=[r for r in w if (f(r["gpu_compute_util"]) or 0)>50]
    def med(k,rows=busy): v=[f(r[k]) for r in rows if f(r[k]) is not None]; return round(st.median(v),1) if v else None
    thr=[int(float(r["gpu_throttle_reasons"] or 0)) for r in busy]
    res[j["model"]]=dict(position=j["position"],tps=round(j["tok_per_s_median"],2),cpu_sys=j["cpu_sys_pct_during"],n_samples=len(w),n_busy=len(busy),
      gpu_mhz_med=med("gpu_mhz_actual"),gpu_mhz_min=min((f(r["gpu_mhz_actual"]) for r in busy),default=None),gpu_tdp_mhz_med=med("gpu_mhz_tdp"),
      gpu_power_W_med=med("tel_gpu_power_W"),pct_throttled=round(100*sum(1 for x in thr if x)/max(1,len(thr)),1),
      pct_pl1=round(100*sum(1 for x in thr if x&1)/max(1,len(thr)),1),pct_pl2=round(100*sum(1 for x in thr if x&2)/max(1,len(thr)),1),pct_pl4=round(100*sum(1 for x in thr if x&4)/max(1,len(thr)),1),pct_thermal=round(100*sum(1 for x in thr if x&8)/max(1,len(thr)),1),
      cpu_perf_med=med("cpu_perf_pct",w),cpu_util_med=med("cpu_util_pct",w),cpu_perf_limit_med=med("cpu_perf_limit_pct",w),gpu_compute_util_med=med("gpu_compute_util",w),
      ac=sorted({r["ac_online"] for r in w}),saver=sorted({r["battery_saver"] for r in w}),scheme=sorted({r["power_scheme"] for r in w}),ecoqos=sorted({r["speed_ecoqos_ctrl/state"] for r in w}))
for k,v in sorted(res.items(),key=lambda x:x[1]["position"]): print(k,v)
if out: json.dump(res,open(out,"w"),indent=1)
