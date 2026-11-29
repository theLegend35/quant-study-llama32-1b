#!/usr/bin/env python3
"""Summarise the 5-round rotated Phase 1 timing repeat (speed-p1r/*.json).
usage: speed_repeat_summary.py <dir> [out.json]"""
import json, glob, sys, statistics as st
D = sys.argv[1]
MODELS = ["fp16","rtn-int8","rtn-int4","gptq-int4","awq-int4","gptq-int4-l1down-rtn-int4"]
CPU_MAX = 30.0  # about twice the 16-18% background load (other dev servers on the laptop); fixed before rounds 4-5 finished
R = {}
for f in glob.glob(f"{D}/speed-*-r*.json"):
    j = json.load(open(f)); R[(j["model"], j["round"])] = j
rounds = sorted({r for _, r in R})
out = {"cpu_threshold": CPU_MAX, "models": {}, "paired": {}, "dropped": []}
for m in MODELS:
    keep = []
    for r in rounds:
        j = R.get((m, r))
        if not j: continue
        if j["cpu_sys_pct_during"] > CPU_MAX:
            out["dropped"].append([m, r, j["cpu_sys_pct_during"]]); continue
        keep.append(j)
    if not keep: continue
    tps = [j["tok_per_s_median"] for j in keep]; tt = [j["ttft_ms_median"] for j in keep]
    ws = [j["peak_rss_mb"] for j in keep]; cm = [j["peak_commit_mb"] for j in keep]
    out["models"][m] = dict(n=len(keep), rounds=[j["round"] for j in keep],
        tps_round_medians=tps, tps_median=st.median(tps), tps_min=min(tps), tps_max=max(tps),
        tps_sd=st.stdev(tps) if len(tps) > 1 else 0.0,
        ttft_median=st.median(tt), ttft_min=min(tt), ttft_max=max(tt),
        ws_median=st.median(ws), ws_min=min(ws), ws_max=max(ws), commit_median=st.median(cm),
        cpu_sys=[j["cpu_sys_pct_during"] for j in keep], positions=[j["position"] for j in keep])
ok = lambda m, r: (m, r) in R and R[(m, r)]["cpu_sys_pct_during"] <= CPU_MAX
for a in ["gptq-int4","awq-int4","gptq-int4-l1down-rtn-int4","rtn-int8","fp16"]:
    d = [R[(a, r)]["tok_per_s_median"] - R[("rtn-int4", r)]["tok_per_s_median"] for r in rounds if ok(a, r) and ok("rtn-int4", r)]
    if d: out["paired"][f"{a} - rtn-int4"] = dict(n=len(d), diffs=d, median=st.median(d), min=min(d), max=max(d))
print(json.dumps({k: v for k, v in out.items() if k != "models"}, indent=1))
for m, v in out["models"].items():
    print(f"{m:27s} n={v['n']} tps med {v['tps_median']:.1f} [{v['tps_min']:.1f}-{v['tps_max']:.1f}] sd {v['tps_sd']:.2f} | ttft {v['ttft_median']:.1f} [{v['ttft_min']:.1f}-{v['ttft_max']:.1f}] | ws {v['ws_median']:.0f} [{v['ws_min']:.0f}-{v['ws_max']:.0f}] commit {v['commit_median']:.0f} | cpu {v['cpu_sys']} pos {v['positions']}")
if len(sys.argv) > 2: json.dump(out, open(sys.argv[2], "w"), indent=1)
