# Phase 1 repeat timing: identical protocol to speed.py (same prompt, 128 prompt tokens, 128 new tokens,
# greedy, GPU, 35 runs with the first 5 discarded), plus per-run arrays, peak commit and CPU-load logging.
# Usage: python speed_round.py <model> <round> <position>
# speed-gpuclk copy: identical measurement; only adds start_time and per-run end timestamps, and writes to speed-gpuclk/.
import sys, json, time, statistics as st, psutil, openvino_genai as og
from pathlib import Path
m, rnd, pos = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
avail_start = psutil.virtual_memory().available/2**20
t0 = time.perf_counter(); pipe = og.LLMPipeline(f"models/ov-{m}", "GPU"); load_s = time.perf_counter()-t0
tok = pipe.get_tokenizer()
base = "The history of science is full of surprising discoveries made by careful observers. " * 40
ids = tok.encode(base).input_ids.data[0][:128].tolist()
prompt = tok.decode(ids)
cfg = og.GenerationConfig(); cfg.max_new_tokens = 128; cfg.min_new_tokens = 128; cfg.do_sample = False
ttft, tps, first_text = [], [], None; start_time = time.strftime("%Y-%m-%dT%H:%M:%S"); run_t = []
me = psutil.Process(); psutil.cpu_percent(None); c0 = sum(me.cpu_times()[:2]); w0 = time.perf_counter()
for i in range(35):
    r = pipe.generate([prompt], cfg); pm = r.perf_metrics
    if i == 0: first_text = r.texts[0]
    run_t.append(time.time())
    if i >= 5: ttft.append(pm.get_ttft().mean); tps.append(pm.get_throughput().mean)
cpu_sys = psutil.cpu_percent(None); cpu_self = 100*(sum(me.cpu_times()[:2])-c0)/(time.perf_counter()-w0)/psutil.cpu_count()
def q(a): s=sorted(a); return s[int(0.025*len(s))], s[min(len(s)-1,int(0.975*len(s)))]
bat = psutil.sensors_battery()
out = dict(model=m, round=rnd, position=pos, prompt_tokens=len(ids), n_timed=len(tps), load_s=load_s,
  ttft_ms_median=st.median(ttft), ttft_ms_mean=st.mean(ttft), ttft_ms_range95=q(ttft),
  tok_per_s_median=st.median(tps), tok_per_s_mean=st.mean(tps), tok_per_s_std=st.stdev(tps), tok_per_s_range95=q(tps),
  peak_rss_mb=me.memory_info().peak_wset/2**20, peak_commit_mb=me.memory_info().peak_pagefile/2**20,
  avail_mb_at_start=avail_start, cpu_sys_pct_during=cpu_sys, cpu_self_pct_during=cpu_self,
  power_plugged=(bat.power_plugged if bat else None), ttft_ms_all=ttft, tok_per_s_all=tps,
  first_output=first_text, og_version=og.__version__, end_time=time.strftime("%Y-%m-%dT%H:%M:%S"), start_time=start_time, run_end_unix=run_t)
print(json.dumps({k: v for k, v in out.items() if not k.endswith("_all")}))
open(f"speed-gpuclk/speed-{m}-r{rnd}.json", "w").write(json.dumps(out, indent=1))

