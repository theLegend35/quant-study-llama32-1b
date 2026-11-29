"""Apply the 5-round rotated speed repeat (Nov 25 2026) to build_paper.py.
Reads speed_repeat_summary.json (tools/speed_repeat_summary.py, CPU drop rule 30%)
and the raw per-cell JSONs. Exact-string replacements; each must match exactly once.
Also fixes the Appendix I ideal-size paragraph (decimal MB wrongly relabelled MiB)."""
import json,sys,statistics as st,pathlib
P=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "/workspace/paper/build_paper.py")
D=pathlib.Path(sys.argv[2] if len(sys.argv)>2 else "/workspace/laptop/speed-p1r")
S=json.load(open(sys.argv[3] if len(sys.argv)>3 else "/workspace/paper/speed_repeat_summary.json"))
src=P.read_text()
assert "SPEED_OLD" not in src, "already applied"
K={"FP16":"fp16","RTN INT8":"rtn-int8","RTN INT4":"rtn-int4","GPTQ INT4":"gptq-int4","AWQ INT4":"awq-int4","GPTQ INT4, one matrix replaced†":"gptq-int4-l1down-rtn-int4"}
M=S["models"]; PD=S["paired"]; assert S["dropped"]==[] and S["cpu_threshold"]==30.0
f1=lambda x:f"{x:.1f}"; neg=lambda s:s.replace("-","−")
sg=lambda x:neg(f"{x:+.1f}")
def rng(lo,hi): return f"{neg(f'{lo:.1f}')}–{neg(f'{hi:.1f}')}"
fp=M["fp16"]
def row(name):
    m=M[K[name]]; r=m["tps_median"]/fp["tps_median"]; pm=m["commit_median"]/fp["commit_median"]-1
    key=f"{K[name]} - rtn-int4"
    if name=="RTN INT4": d="(reference)"
    else:
        p=PD[key]; d=f"{sg(p['median'])} ({sg(p['min'])} to {sg(p['max'])})"
    return [name,f1(m["ttft_median"]),f"{f1(m['tps_median'])} ({m['tps_min']:.1f}–{m['tps_max']:.1f})",f"{r:.2f}×",d,"{:,}".format(round(m["commit_median"])),"—" if name=="FP16" else neg(f"{pm*100:+.0f}%")]
T4=[["Version","TTFT (ms)","Decode, tokens/s (range over rounds)","Decode vs FP16","Paired Δ decode vs RTN INT4 (range)","Peak commit (MiB)","Peak commit vs FP16"]]+[row(n) for n in K]
# per-round appendix table
RT=[["Version"]+[f"Round {r}" for r in range(1,6)]+["Earlier single session"]]
OLD={"FP16":"25.0","RTN INT8":"42.3","RTN INT4":"65.7","GPTQ INT4":"59.9","AWQ INT4":"65.3","GPTQ INT4, one matrix replaced†":"—"}
cpus=[]
for n,k in K.items():
    cells=[]
    for r in range(1,6):
        j=json.load(open(D/f"speed-{k}-r{r}.json")); cpus.append(j["cpu_sys_pct_during"])
        cells.append(f"{j['tok_per_s_median']:.1f} ({j['position']}; {j['cpu_sys_pct_during']:.0f}%)")
    RT.append([n]+cells+[OLD[n]])
j3=json.load(open(D/"speed-rtn-int8-r3.json")); t3=j3["tok_per_s_all"]
assert t3[28]<0.02 and len(t3)==30
pre28=st.median(t3[:28])
V=dict(fpt=f1(fp["tps_median"]),i8t=f1(M["rtn-int8"]["tps_median"]),fptt=f1(fp["ttft_median"]),i8tt=f1(M["rtn-int8"]["ttft_median"]),
 i8r=f"{M['rtn-int8']['tps_median']/fp['tps_median']:.2f}",i8m=round((1-M['rtn-int8']['commit_median']/fp['commit_median'])*100),
 i8pct=round(M['rtn-int8']['commit_median']/fp['commit_median']*100))
i4=[M[k] for k in ("rtn-int4","gptq-int4","awq-int4")]
i4m=[round((1-m["commit_median"]/fp["commit_median"])*100) for m in i4]; i4r=[m["tps_median"]/fp["tps_median"] for m in i4]
i4tt=[m["ttft_median"] for m in i4]
ttfall=[round((1-m["ttft_median"]/fp["ttft_median"])*100) for m in [M["rtn-int8"]]+i4]
print("INT4 commit reduction",i4m,"ratios",[f"{x:.2f}" for x in i4r],"TTFT falls",ttfall,"int8 r3 pre-sleep median",round(pre28,2))
assert set(i4m)<= {50,51} and all(2.55<x<2.65 for x in i4r)
TT=f"{min(ttfall)}–{max(ttfall)}%"
g,a,pt=PD["gptq-int4 - rtn-int4"],PD["awq-int4 - rtn-int4"],PD["gptq-int4-l1down-rtn-int4 - rtn-int4"]
r4=M["rtn-int4"]; pa=M["gptq-int4-l1down-rtn-int4"]
def rep(old,new,count=1):
    global src
    n=src.count(old); assert n==count,(n,old[:80]); src=src.replace(old,new)
# 1 data
rep('''SPEED={  # TTFT ms, decode tok/s, peak working set MiB''','''SPEED_OLD={  # earlier single session (Nov 2026): TTFT ms, decode tok/s, peak working set MiB''')
rep('''NOBOS={''','SPEED={  # 5-round rotated repeat, median of round medians: TTFT ms, decode tok/s, peak commit MiB\n'+"".join(f' "{n}":("{f1(M[K[n]]["ttft_median"])}","{f1(M[K[n]]["tps_median"])}","{round(M[K[n]]["commit_median"]):,}"),\n' for n in list(K)[:5])+'}\nT4_ROWS='+json.dumps(T4,ensure_ascii=False)+'\nT_ROUNDS='+json.dumps(RT,ensure_ascii=False)+'\nNOBOS={')
# 2 Table 4
rep('''rows=[["Version","TTFT, median (ms)","Decode (tokens/s)","Decode vs FP16","Peak memory (MiB)","Peak memory vs FP16"]]
for m in MODELS:
    s=SPEED[m]; r=num(s[1])/num(SPEED["FP16"][1]); pm=num(s[2])/num(SPEED["FP16"][2])-1
    rows.append([m,s[0],s[1],f"{r:.2f}×","{:,}".format(int(num(s[2]))),"—" if m=="FP16" else f"{pm*100:+.0f}%".replace("-","−")])
table(rows,[1.1,1.05,1.0,0.95,1.1,1.1],cap="Measured efficiency on the Intel Core Ultra 7 155H laptop (Arc GPU, OpenVINO GenAI, batch size 1; 128-token prompt, 128 new tokens, greedy; median of 30 runs after 5 warm-ups). Peak memory is the process working set, which includes the GPU’s shared memory. Ratio columns are computed from the measured values.",fs=8.5)''',
'''table(T4_ROWS,[1.2,0.6,1.05,0.65,1.25,0.75,0.75],cap="Measured efficiency on the Intel Core Ultra 7 155H laptop (Arc GPU, OpenVINO GenAI 2026.4.1, batch size 1; 128-token prompt, 128 new tokens, greedy). Five rounds, each running every version once in a rotated order; within a round each cell is the median of 30 timed runs after 5 warm-ups. Values are the median of the five round medians, with the range over rounds in parentheses. Paired Δ is the median over rounds of the same-round difference from RTN INT4 (tokens/s), with its range. Peak commit is the process’s private bytes, which include the GPU’s allocations in shared system memory; it replaces the working-set metric of the earlier single-session measurement, which Windows trimming made unstable (FP16: 3,731 to 5,502 MiB across rounds). No round met the pre-specified drop rule (system CPU above 30%). Per-round values and the earlier single-session values are in Appendix I, Table 36. † Diagnostic model (Table 2 note).",fs=7.5)''')
# 3 Section 4.2 paragraph
rep('''Lower precision made generation both faster and lighter (Table 4). RTN INT8 raised decode throughput from 25.0 to 42.3 tokens/s (1.7×), cut TTFT from 41.2 to 24.7 ms and reduced peak memory by 34%. RTN and AWQ INT4 reached about 65 tokens/s (2.6×) with TTFT of 16.5–16.9 ms, and all INT4 versions reduced peak memory by 54–56%. GPTQ INT4 decoded more slowly (59.9 tokens/s, 2.4×) despite the same format and size; we did not investigate the cause. ''',
f'''Lower precision made generation both faster and lighter (Table 4). RTN INT8 raised decode throughput from {V['fpt']} to {V['i8t']} tokens/s ({V['i8r']}×), cut TTFT from {V['fptt']} to {V['i8tt']} ms and reduced peak commit by {V['i8m']}%. All three INT4 methods reached about 62 tokens/s ({min(i4r):.2f}–{max(i4r):.2f}×) with TTFT of {min(i4tt):.1f}–{max(i4tt):.1f} ms and reduced peak commit by about 50%. The INT4 methods did not differ in speed. Paired by round, GPTQ minus RTN INT4 was {sg(g['median'])} tokens/s (range {sg(g['min'])} to {sg(g['max'])}) and AWQ minus RTN INT4 {sg(a['median'])} ({sg(a['min'])} to {sg(a['max'])}), while all INT4 versions moved together by up to 9 tokens/s from round to round (RTN INT4: {r4['tps_min']:.1f} to {r4['tps_max']:.1f}). The slower GPTQ value in our earlier single-session measurement (59.9 versus 65.7 tokens/s for RTN) was therefore run-to-run variation, not a property of the GPTQ model. The GPTQ model with one matrix replaced, which has the same format, also stayed within this spread ({pa['tps_median']:.1f} tokens/s; paired {sg(pt['median'])}, range {sg(pt['min'])} to {sg(pt['max'])}). Absolute throughput in the repeat was 5–9% lower than in the earlier session for every version except GPTQ (4% higher); apart from GPTQ, the ratios to FP16 changed by at most 0.06×. ''')
rep('''Peak memory fell less than the bit width suggests, only to 66% and 44–46% of FP16, because''',f'''Peak commit fell less than the bit width suggests, only to {V['i8pct']}% and about 50% of FP16, because''')
rep('''Four-task average accuracy versus measured peak memory (left)''','''Four-task average accuracy versus measured peak commit (left)''')
rep('''axs[0].set_xlabel("Peak process memory (GiB)",fontsize=8.5)''','''axs[0].set_xlabel("Peak commit (GiB)",fontsize=8.5)''')
rep('''axs[0].set_xlim(2.0,6.0); axs[1].set_xlim(20,72)''','''axs[0].set_xlim(2.6,6.6); axs[1].set_xlim(20,72)''')
# 4 LoRA section / Table 6 caption
rep('''Phase 1 reported working set without LoRA, so we treat Tables 4 and 6 as separate measurements and do not mix the two memory metrics.''','''Tables 4 and 6 both report peak commit, but they come from separate sessions, so we compare versions within each table rather than across them.''')
rep('''same prompt and run counts as Table 4)''','''same prompt and per-round run counts as Table 4)''')
rep('''Peak memory is peak commit (private bytes), not the working-set metric of Table 4.''','''Peak memory is peak commit (private bytes), as in Table 4, but from a separate session.''')
# 5 abstract, RQ2, guidance, conclusion
rep('''(not significant), with 1.7× decode throughput and 34% lower peak memory. On the six-task''',f'''(not significant), with {float(V['i8r']):.1f}× decode throughput and {V['i8m']}% lower peak memory. On the six-task''')
rep('''INT4 raises throughput about 2.6× (RTN, AWQ) and cuts peak memory by 54–56%.''','''INT4 raises throughput about 2.6× and cuts peak memory by about 50%, with no measurable speed difference between RTN, GPTQ and AWQ.''')
rep('''lower precision translated into real speed and memory gains, but smaller than the bit-width ratios: 1.7× decode throughput and 34% less peak memory at INT8, and about 2.6× throughput and 54–56% less memory at INT4 (RTN, AWQ). GPTQ INT4 was slower (2.4×) at the same size. TTFT also fell, by 40–60%.''',
f'''lower precision translated into real speed and memory gains, but smaller than the bit-width ratios: {float(V['i8r']):.1f}× decode throughput and {V['i8m']}% less peak memory at INT8, and about 2.6× throughput and about 50% less peak memory at INT4. RTN, GPTQ and AWQ INT4 ran at the same speed within run-to-run variation (paired medians within 0.4 tokens/s of RTN INT4 over five rotated rounds); the slower GPTQ figure in an earlier single session did not replicate. TTFT also fell, by {TT}.''')
rep('''INT8 is a low-risk choice that yields 1.7× decode throughput and a third less peak memory''',f'''INT8 is a low-risk choice that yields {float(V['i8r']):.1f}× decode throughput and about a third less peak memory''')
rep('''(0.559 vs 0.562; not significant) with 1.7× decode throughput and 34% lower peak memory;''',f'''(0.559 vs 0.562; not significant) with {float(V['i8r']):.1f}× decode throughput and {V['i8m']}% lower peak memory;''')
rep('''INT4 delivered about 2.6× throughput and 54–56% lower peak memory at a 2–4 point accuracy cost;''','''INT4 delivered about 2.6× throughput and about 50% lower peak memory at a 2–4 point accuracy cost, at the same speed for all three methods;''')
# 6 hypotheses
rep('''Supported for peak memory (66% and 44–46% of FP16).''',f'''Supported for peak memory (peak commit {V['i8pct']}% and about 50% of FP16).''')
rep('''["H6","Decode part supported (1.7× and 2.4–2.6× vs 2× and ~3.2× smaller files); TTFT part not supported (TTFT fell 40–60%)."],''',
f'''["H6","Decode part supported ({V['i8r']}× and {min(i4r):.2f}–{max(i4r):.2f}× vs 2× and 3.2× smaller files; five rotated rounds, all three INT4 methods equal within run-to-run variation); TTFT part not supported (TTFT fell {TT})."],''')
# 7 Appendix I metric definitions + ideal-size units
rep('''["Peak memory","Peak working set of the inference process (psutil), in MiB","Includes GPU allocations, because the Arc GPU uses shared system RAM"],''','''["Peak memory","Peak commit (private bytes) of the inference process (psutil), in MiB; peak working set also logged","Includes GPU allocations, because the Arc GPU uses shared system RAM"],''')
rep('''"128-token prompt; 5 warm-up runs discarded; median of 30 timed runs"],''','''"128-token prompt; 5 warm-up runs discarded; median of 30 timed runs per cell. Phase 1 (Table 4): five rounds in rotated order, median of round medians"],''')
rep('''cap="Efficiency metrics. All memory and size figures in this paper are in MiB (2²⁰ = 1,048,576 bytes).")''','''cap="Efficiency metrics. Memory and file sizes are in MiB (2²⁰ = 1,048,576 bytes); only the ideal-size derivation below uses decimal MB (10⁶ bytes), as stated there.")''')
for o,n in [("In FP16 that is 2,471.6 MiB","In FP16 that is 2,471.6 MB (decimal, 10⁶ bytes)"),("need 501.7 MiB","need 501.7 MB"),("needs 263.1 MiB","needs 263.1 MB"),("total ideal is 764.9 MiB","total ideal is 764.9 MB"),("ideal is 1,236.9 MiB","ideal is 1,236.9 MB")]: rep(o,n)
rep('''Memory is the peak process commit and working set in that round, in megabytes.''','''Memory is the peak process commit and working set in that round, in MiB.''')
# 8 new appendix table after the final hypothesis-status table
anchor='''],[1.0,5.5],cap="Status of the pre-specified hypotheses after Phase 1, the RTN part of Phase 2, and the laptop LoRA speed measurements.")'''
note=(f'''para("**Phase 1 speed repeat.** Table 4 comes from a repeat run on 25 November 2026 after the earlier single-session measurement showed GPTQ INT4 about 9% slower than RTN INT4 at the same size. Each of five rounds ran all six versions once in fresh processes, in a rotated order that was reversed in even rounds, with a keep-awake request, logging system CPU, peak commit and peak working set per cell (script phase1/speed-repeat/speed_round.py). The drop rule, fixed before analysis, was to exclude any cell with system CPU above 30%; system CPU ranged from {min(cpus):.0f}% to {max(cpus):.0f}% and no cell was dropped. During round 3 the laptop was put to sleep by an application request (Windows System events 187 and 42, sleep reason ‘Application API’, 19:58:57 local time), which a keep-awake request cannot block; it resumed 3 h 17 min later. The sleep fell in the 29th of 30 timed runs of RTN INT8, which recorded {t3[28]:.2f} tokens/s (128 tokens spread over the sleep), and the 30th recorded {t3[29]:.1f}. The drop rule does not cover this case, so the cell is kept: its median over the 28 runs before the sleep is {pre28:.1f} tokens/s, against {j3['tok_per_s_median']:.1f} for all 30, and the INT8 median of round medians ({V['i8t']}) is the same either way. Rounds 4 and 5 ran after the resume. Throughput of all INT4 versions dropped by about 6 tokens/s in round 5 and for two versions in round 4; system CPU in those cells was only weakly related to throughput (Spearman ρ = −0.31 over the 20 INT4 cells), and the round-level cause was not identified because GPU clocks were not logged. Because the shift affects all versions in a round, the rotated, paired design absorbs it.")\n'''
 f'''table(T_ROUNDS,[1.3,0.85,0.85,0.85,0.85,0.85,0.9],cap="Phase 1 decode throughput per round (tokens/s; median of 30 timed runs, with the version’s position in the round’s order and the system CPU load during the cell in parentheses), and the earlier single-session values that an earlier draft reported as Table 4. † GPTQ INT4 with layers.1.mlp.down_proj replaced by its RTN INT4 weights (diagnostic; Appendix F).",fs=7.5)''')
rep(anchor,anchor+"\n"+note)
rep("INT4 roughly halves memory again and adds further throughput","INT4 brings peak memory down to about half of FP16 and adds further throughput")
P.write_text(src); print("patched",P)
