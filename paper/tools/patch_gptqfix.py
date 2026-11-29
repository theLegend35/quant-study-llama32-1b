#!/usr/bin/env python3
"""GPTQ claims rewrite after the patched-GPTQ accuracy re-run (outside-review follow-up, step 4).

    python3 /workspace/paper/tools/patch_gptqfix.py
    python3 /workspace/paper/build_paper.py

Run after tools/patch_disk.py. Accuracy and paired numbers come from
phase1/stats/p1_paired_results.json (Holm family of 10, pre-registered in
phase1/stats/PREREGISTRATION_patched_gptq.md before the run). Timing claims are
handled separately by tools/patch_timing.py.
"""
from pathlib import Path
import json, re, ast, sys
sys.path.insert(0, "/workspace/paper/tools")
from p1_rows import main_rows, task_rows

P = Path("/workspace/paper/build_paper.py")
J = json.load(open("/workspace/repo/quant-study-llama32-1b/phase1/stats/p1_paired_results.json"))
src = P.read_text()

def rep(old, new, label, count=1):
    global src
    n = src.count(old)
    assert n == count, f"{label}: expected {count}, found {n}: {old[:100]}"
    src = src.replace(old, new)

# ---------------- sanity: numbers used below ----------------
M = {r["name"]: r for r in J["main"]}
acc = J["accuracy"]["gptq-int4-l1down-rtn"]
assert f"{acc['arc_challenge']:.4f}" == "0.3456" and f"{acc['hellaswag']:.4f}" == "0.6057"
assert round(J["four_task_avg"]["gptq-int4-l1down-rtn"], 3) == 0.533
assert round(M["Patched GPTQ INT4 vs RTN INT4"]["diff"], 2) == 0.21
assert round(M["AWQ INT4 vs patched GPTQ INT4"]["diff"], 2) == 1.64
assert round(M["Patched GPTQ INT4 vs GPTQ INT4"]["diff"], 2) == 1.03
assert round(M["GPTQ INT4 vs RTN INT4"]["p_holm"], 2) == 0.06
assert round(M["RTN INT8 vs FP16"]["p_holm"], 2) == 0.01

# ---------------- references ----------------
rep(''' "winogrande":'Sakaguchi, K.''', ''' "sinks":'Xiao, G., Tian, Y., Chen, B., Han, S., & Lewis, M. (2024). Efficient streaming language models with attention sinks. ICLR 2024. arXiv:2309.17453. https://arxiv.org/abs/2309.17453',
 "massive":'Sun, M., Chen, X., Kolter, J. Z., & Liu, Z. (2024). Massive activations in large language models. COLM 2024. arXiv:2402.17762. https://arxiv.org/abs/2402.17762',
 "gptqmissue":'ModelCloud. (2026). GPTQModel issue #4393: Llama-3.2-1B-Instruct: GPTQ is worse than plain RTN because the BOS attention-sink activation dominates the Hessian of layers.1.mlp.down_proj (16 November 2026); and issue #4742: GPTQ desc_act=True on Llama-3.1-8B is worse than RTN: layers.1.mlp.down_proj columns saturate on BOS-sink Hessian (17 November 2026). GitHub issue reports written during AI-assisted code review; not peer-reviewed. https://github.com/ModelCloud/GPTQModel/issues/4393 and https://github.com/ModelCloud/GPTQModel/issues/4742',
 "onetoken":'Anonymous. (2026). One token owns the calibration Hessian: Why layer-wise quantization can silently break instruction following. Submitted to ICLR 2027; under review, not yet peer-reviewed or accepted. https://openreview.net/forum?id=nsIAFF5JI9',
 "nncfgptq":'OpenVINO Toolkit. NNCF 3.4.0 source, GPTQ implementation (natural column order; damping 10% of the mean Hessian diagonal). https://github.com/openvinotoolkit/nncf/blob/v3.4.0/src/nncf/quantization/algorithms/weight_compression/gptq.py',
 "winogrande":'Sakaguchi, K.''', "refs")

# ---------------- abstract ----------------
rep("Small language models on consumer laptops are limited by memory capacity and bandwidth. ",
    "Small language models on laptops are limited by memory. ", "abstract hook")
rep("On the four-task average (ARC-Challenge, ARC-Easy, HellaSwag, WinoGrande), RTN INT8 is 0.559",
    "On four zero-shot tasks, RTN INT8 is 0.559", "abstract four-task")
rep("GPTQ INT4 WikiText-2 perplexity is 424 under the standard protocol, from one matrix column.",
    "GPTQ’s deficit comes from one corrupted weight column, a known attention-sink failure (BOS-free perplexity 424); with that matrix replaced, GPTQ ties RTN.",
    "abstract GPTQ")

# ---------------- intro bullet ----------------
rep("Diagnostics of the GPTQ INT4 WikiText failure (one input column of layers.1.mlp.down_proj) and of AWQ’s folded scales and 0.966 median scale product.",
    "Diagnostics of the GPTQ INT4 failure, traced to one input column of layers.1.mlp.down_proj (a known attention-sink failure mode of GPTQ), with a pre-registered accuracy re-run of the GPTQ model with that one matrix replaced; and of AWQ’s folded scales and 0.966 median scale product.",
    "intro bullet")

# ---------------- related work: new paragraph ----------------
rep("Rather than proposing a new adaptation method, we hold the LoRA recipe fixed and vary only the compression method of the frozen base, with FP16 + LoRA as the control.\")",
    "Rather than proposing a new adaptation method, we hold the LoRA recipe fixed and vary only the compression method of the frozen base, with FP16 + LoRA as the control.\")\n"
    "para(\"**Attention sinks and GPTQ failures.** Llama-family models place very large activations on the first token, which then acts as an attention sink {sinks, massive}. Two recent issue reports for the GPTQModel library describe GPTQ failing on Llama-3.2-1B-Instruct and Llama-3.1-8B in the same matrix we identify, layers.1.mlp.down_proj, because rows from the BOS token dominate the calibration Hessian {gptqmissue}. These reports were written during AI-assisted code review and are not peer-reviewed, so we cite them as independent reports of the same symptom, not as established results. A submission to ICLR 2027 that is still under review analyzes a related failure in which GPTQ writes its rounding error into the down-projection that forms the attention sink {onetoken}. Section 4.3 is therefore a confirmation of this failure mode in another toolkit (NNCF), not a new finding.\")",
    "related work para")

# ---------------- 3.3 Holm family ----------------
rep("and to the seven Phase 1 comparisons (each method versus FP16, plus AWQ vs RTN INT4, GPTQ vs RTN INT4, and AWQ vs GPTQ).",
    "and to ten Phase 1 comparisons: each method versus FP16; AWQ vs RTN INT4, GPTQ vs RTN INT4 and AWQ vs GPTQ; and three comparisons with the patched GPTQ model of Section 4.3, which were added in a pre-registration note before that model was evaluated.",
    "3.3 holm")

# ---------------- 4.1 Table 2: patched row ----------------
rep('''    rows.append([m,a[0],a[1],a[2],a[3],a[4],"—" if m=="FP16" else f"{d:+.3f}".replace("-","−"),a[5]])
table(rows,[1.05,0.65,0.65,0.7,0.7,0.85,0.85,0.95],cap="Zero-shot accuracy (fraction correct). ARC-C, ARC-E and HellaSwag: acc_norm; WinoGrande: acc. Approximate SEs: ±0.014 (ARC-C, WinoGrande), ±0.010 (ARC-E), ±0.005 (HellaSwag).",fs=8.5)''',
    '''    rows.append([m,a[0],a[1],a[2],a[3],a[4],"—" if m=="FP16" else f"{d:+.3f}".replace("-","−"),a[5]])
rows.append(["GPTQ INT4, one matrix replaced†",".3456",".5703",".6057",".6093",".533","−0.029","730"])
table(rows,[1.05,0.65,0.65,0.7,0.7,0.85,0.85,0.95],cap="Zero-shot accuracy (fraction correct). ARC-C, ARC-E and HellaSwag: acc_norm; WinoGrande: acc. Approximate SEs: ±0.014 (ARC-C, WinoGrande), ±0.010 (ARC-E), ±0.005 (HellaSwag). † Diagnostic model, not a separate method: the GPTQ INT4 model with only layers.1.mlp.down_proj replaced by its RTN INT4 weights (Section 4.3); size is that of the pure-INT4 version.",fs=8.5)''',
    "table 2")
rep("GPTQ is not better than RTN: it is slightly higher on ARC-Challenge (within one SE) and lower on the other three tasks.",
    "The GPTQ model we built is not better than RTN: it is slightly higher on ARC-Challenge (within one SE) and lower on the other three tasks. Section 4.3 shows that most of this deficit comes from one defective weight matrix (last row of Table 2).",
    "4.1 gptq sentence")
rep('''rows=[["Version","BoolQ (acc)","PIQA (acc_norm)","WikiText-2 word ppl ↓"]]+[[m]+list(EXT[m]) for m in MODELS]
table(rows,[1.4,1.4,1.4,1.9],cap="Extended evaluation. WikiText-2 word perplexity uses max_length = 2048 with BOS at the start of every 2048-token window (headline protocol; the standard protocol is discussed in Section 4.3).",fs=8.5)''',
    '''rows=[["Version","BoolQ (acc)","PIQA (acc_norm)","WikiText-2 word ppl ↓"]]+[[m]+list(EXT[m]) for m in MODELS]+[["GPTQ INT4, one matrix replaced†",".543",".724","18.67"]]
table(rows,[1.4,1.4,1.4,1.9],cap="Extended evaluation. WikiText-2 word perplexity uses max_length = 2048 with BOS at the start of every 2048-token window (headline protocol; the standard protocol is discussed in Section 4.3). † Diagnostic model (Table 2 note).",fs=8.5)''',
    "table 3")
rep("RTN INT8 is 0.42 points below FP16 (paired 95% CI −0.69 to −0.15, Holm p = 0.006)",
    "RTN INT8 is 0.42 points below FP16 (paired 95% CI −0.69 to −0.15, Holm p = 0.01)", "4.1 int8 holm")
rep("and GPTQ is 0.82 points below RTN INT4 (95% CI −1.57 to −0.10, Holm p = 0.03).",
    "and GPTQ is 0.82 points below RTN INT4 (95% CI −1.57 to −0.10, p = 0.03), which is not significant after Holm correction over the ten Phase 1 comparisons (Holm p = 0.06).",
    "4.1 gptq holm")

# ---------------- 4.3 split: column subsection + other diagnostics ----------------
OLD43 = src[src.index('H2("4.3 Diagnostics")'):src.index('para("The same stored-weight comparison shows large raw differences for AWQ')]
NEW43 = '''H2("4.3 One defective weight column in the GPTQ model")
para("Under the standard lm-evaluation-harness WikiText protocol, in which only the first window of each document begins with BOS, GPTQ INT4 word perplexity is 423.7, against 12.89–15.59 for the other four models; an identical rebuild gave 423.66. The failure is tied to BOS and is isolated to one of the 112 compressed matrices, layers.1.mlp.down_proj, and within it mainly to input column 2558, whose column-error norm is 2.68 against 0.08 for RTN (one weight moved from 0.052 to −0.781). Ablations that change the calibration data, the quantization grid and NNCF’s scale estimation do not remove the defect. Details are in Appendix F.")
para("To test whether this one matrix also explains GPTQ’s weaker accuracy, we replaced it with its RTN INT4 weights and left the other 111 GPTQ matrices unchanged. Accuracy was measured on a version that stores this matrix as FP16 values equal to the RTN INT4 weights. A pure-INT4 version with the RTN codes and scales copied in has identical weights, the same graph and the same file size as the other INT4 models (765,067,477 bytes), and the same standard-protocol perplexity (14.86, against 14.89 for AWQ and 15.59 for RTN); it is the version timed in Section 4.2. Before the run we pre-registered three added comparisons, which raises the Phase 1 Holm family from seven to ten (Appendix B). The patched model’s four-task average is 0.533 (RTN 0.523, AWQ 0.541, unpatched GPTQ 0.518; Table 2). On the six-task average the patch gains 1.03 points over unpatched GPTQ (95% CI +0.47 to +1.61, Holm p < 0.01), mostly on HellaSwag (+2.34), and is not distinguishable from RTN (+0.21, 95% CI −0.47 to +0.91, Holm p = 0.56). AWQ remains 1.64 points higher (95% CI +0.94 to +2.35, Holm p < 0.01).")
para("The patch does not change BoolQ (−0.15 points, p = 0.85). Every INT4 model answers “yes” less often than FP16: the share of “yes” answers is 0.64 for FP16, 0.44 for RTN and AWQ, and 0.37–0.38 for both GPTQ models, while 62% of the correct answers are “yes”. This shift, not the defective column, keeps both GPTQ models below RTN on BoolQ, and it is why the patched model leads RTN on the four Table 2 tasks (+0.93 points, p = 0.03, uncorrected) but not on the six-task average. In short, the defective column accounts for GPTQ’s deficit relative to RTN but not for AWQ’s advantage. The patched model is a diagnostic, not a separate method: it shows what this GPTQ build would score without the defect, not what GPTQ achieves in general.")
para("This failure mode is already known for GPTQ on Llama-3 models (Section 2): issue reports for another library locate it in the same matrix and attribute it to BOS-token rows dominating the calibration Hessian {gptqmissue}. Our case adds that NNCF 3.4.0, which quantizes columns in their natural order with 10% damping {nncfgptq}, shows the same defect at INT4 with two calibration sets. We did not measure the calibration Hessian, so we do not claim a verified mechanism.")

H2("4.4 Other diagnostics")
'''
src = src.replace(OLD43, NEW43)
assert src.count('H2("4.3 One defective weight column in the GPTQ model")') == 1

# renumber old 4.4-4.6 -> 4.5-4.7 (headings and cross references only)
rep('H2("4.6 Statistical tests")', 'H2("4.7 Statistical tests")', "h 4.6")
rep('H2("4.5 LoRA speed and memory on the laptop")', 'H2("4.6 LoRA speed and memory on the laptop")', "h 4.5")
rep('H2("4.4 LoRA recovery (Phase 2)")', 'H2("4.5 LoRA recovery (Phase 2)")', "h 4.4")
rep("Sections 4.1–4.3 report Phase 1 (laptop, OpenVINO). Sections 4.4–4.6 report",
    "Sections 4.1–4.4 report Phase 1 (laptop, OpenVINO) and diagnostics. Sections 4.5–4.7 report", "results intro")
n_before = len(re.findall(r"Section 4\.[4-6]\b", src))
src = re.sub(r"Section 4\.([4-6])\b", lambda m: f"Section 4.{int(m.group(1))+1}", src)
print("renumbered cross refs:", n_before)
# the 4.4 'Other diagnostics' block itself must not have been shifted: it is never referred to by number elsewhere

# ---------------- discussion RQ1 ----------------
rep("On the six-task average the 0.42-point INT8 gap is significant (Holm p = 0.006), driven mainly by BoolQ. At INT4, AWQ loses less than RTN (2.1 vs 3.8 four-task points), and GPTQ does not improve on RTN. That GPTQ result is for NNCF 3.4.0 on this 1B model and should not be read as a general ranking of GPTQ against AWQ.",
    "On the six-task average the 0.42-point INT8 gap is significant (Holm p = 0.01), driven mainly by BoolQ. At INT4, AWQ loses less than RTN (2.1 vs 3.8 four-task points). The GPTQ model we built is no better than RTN, and Section 4.3 shows why: one defective weight matrix, a known attention-sink failure of GPTQ on Llama-3 models {gptqmissue}, accounts for its deficit. With that matrix replaced, GPTQ ties RTN on the six-task average and still trails AWQ. These GPTQ results are for NNCF 3.4.0 on this 1B model and are not a general ranking of GPTQ against AWQ. A practical lesson is to screen a GPTQ build for single-matrix outliers, for example by comparing per-column weight error with RTN, before using it.",
    "RQ1")
rep("The GPTQ diagnosis is specific to Llama-3.2-1B and NNCF 3.4.0; the proposed mechanism was not verified, and the patched models are not pure INT4.",
    "The GPTQ diagnosis is specific to Llama-3.2-1B and NNCF 3.4.0, and its mechanism was not verified; the patched GPTQ model is a diagnostic, evaluated once.",
    "limitations")

# ---------------- conclusion ----------------
rep("AWQ recovered about half of RTN’s loss, while NNCF GPTQ did not improve on RTN. GPTQ INT4 also failed on inputs without BOS (perplexity 424), a reproducible defect localized to one column of one weight matrix.",
    "AWQ recovered about half of RTN’s loss. NNCF GPTQ did not improve on RTN; its deficit traced to one defective weight column, a known attention-sink failure mode that also breaks inputs without BOS (perplexity 424). With that one matrix replaced, GPTQ tied RTN (six-task +0.21 points, not significant) and stayed 1.64 points below AWQ.",
    "conclusion")

# ---------------- Appendix B ----------------
p1_main = [['Comparison', 'Diff.', '95% CI', 'p (boot.)', 'Holm p (boot.)', 'McNemar: first-only / second-only questions', 'McNemar p', 'Holm p (McNemar)']] + main_rows(J, J["main"])
s = J["secondary"][0]
from p1_rows import sgn, ci, pb, pm
p1_main.append([s["name"] + " †", sgn(s["diff"]), ci(s["lo"], s["hi"]), pb(s["p"], s["p_at_floor"]), "—",
                f"{s['mcnemar_pooled']['a_only']}/{s['mcnemar_pooled']['b_only']}", pm(s["mcnemar_pooled"]["p"]), "—"])
p1_task = [['Comparison', 'Task', 'Diff.', '95% CI', 'p (boot.)', 'McNemar p']] + task_rows([(r["name"], J["per_task"][r["name"]]) for r in J["main"]])
i = src.index("P1_APP_MAIN="); j = src.index("\n", i)
src = src[:i] + "P1_APP_MAIN=" + repr(p1_main) + src[j:]
i = src.index("P1_APP_TASK="); j = src.index("\n", i)
src = src[:i] + "P1_APP_TASK=" + repr(p1_task) + src[j:]
rep("The five Phase 1 models were later re-run on the same laptop",
    "The five Phase 1 models, and later the patched GPTQ diagnostic model of Section 4.3, were re-run on the same laptop", "appB data")
rep("(19,965 questions; document IDs were identical and in the same order for all five models).",
    "(19,965 questions; document IDs were identical and in the same order for all six models).", "appB ids")
rep("The Holm correction is applied to all seven comparisons: RTN INT8, RTN INT4, GPTQ INT4 and AWQ INT4 each versus FP16, and the three INT4-method contrasts AWQ vs RTN INT4, GPTQ vs RTN INT4, and AWQ vs GPTQ. No comparison is left outside the family.",
    "The Holm correction is applied to ten comparisons: RTN INT8, RTN INT4, GPTQ INT4 and AWQ INT4 each versus FP16; the three INT4-method contrasts AWQ vs RTN INT4, GPTQ vs RTN INT4, and AWQ vs GPTQ; and patched GPTQ vs RTN INT4, AWQ vs patched GPTQ, and patched vs unpatched GPTQ. The family was seven before the patched-GPTQ run; the three added comparisons were fixed in phase1/stats/PREREGISTRATION_patched_gptq.md (committed before the run started). Bootstrap draws are made once, before any comparison, so the seven original differences, CIs and raw p-values are unchanged; only their Holm-adjusted p-values grew. Patched GPTQ vs FP16 is reported but not in the family.",
    "appB family")
rep("The six-task average, which adds BoolQ and PIQA, makes both contrasts significant; the INT8 gap is driven mainly by BoolQ",
    "On the six-task average, which adds BoolQ and PIQA, the INT8 gap is significant (Holm p = 0.01), while GPTQ versus RTN INT4 has p = 0.03 but Holm p = 0.06 over the ten comparisons; the INT8 gap is driven mainly by BoolQ",
    "appB text")
rep("These paired tests do not isolate a mechanism for the HellaSwag drop; they are consistent with GPTQ already being the weakest INT4 method in Tables 2 and 3.",
    "Replacing GPTQ’s defective layers.1.mlp.down_proj recovers most of the HellaSwag drop (+2.34 points versus unpatched GPTQ) but not the BoolQ loss (Section 4.3).",
    "appB hellaswag")
rep("Holm correction over all seven comparisons; values marked < 0.01 are bounds limited by bootstrap resolution.",
    "Holm correction over the ten comparisons (seven original, three pre-registered with the patched GPTQ model); values marked < 0.01 are bounds limited by bootstrap resolution. † Secondary comparison, outside the Holm family.",
    "appB caption")

# ---------------- Appendix F ----------------
rep("This suggests that the defect also contributes to GPTQ’s weaker headline results, although we did not re-run the accuracy tasks on the patched model.",
    "The defect therefore also affects text that begins with BOS. A later accuracy re-run on the patched model (Section 4.3) confirmed that it accounts for GPTQ’s accuracy deficit relative to RTN.",
    "appF localization")
rep("Patched models store the replaced matrix in FP16 and are not pure INT4 models. All accuracy evaluations in Sections 4.1 and 4.2 supplied BOS to every model, so the main comparison is unaffected; we therefore treat with-BOS perplexity as the headline metric and this as a secondary robustness result.",
    "The patched models in the ablation tables store the replaced matrix as FP16 values equal to the RTN INT4 weights; a pure-INT4 version with identical weights, graph and file size was built later for timing (diag/graft_l1down_int4.py) and gives the same standard-protocol perplexity (14.86). All accuracy evaluations supplied BOS (lm-evaluation-harness 0.4.13 keeps the Llama tokenizer’s default of adding it), but this did not protect the main comparison as an earlier draft claimed: with BOS on every window, patching the matrix lowers perplexity from 20.68 to 18.67, and on the six accuracy tasks it gains 1.03 points (Section 4.3). The failure mode matches published issue reports for another GPTQ library {gptqmissue}.",
    "appF scope")
rep("The proposed mechanism was not verified, and the patched models are not pure INT4, because the replaced matrix is stored as FP16 holding RTN values.",
    "The proposed mechanism was not verified. The ablation patches store the replaced matrix as FP16 holding RTN values; the pure-INT4 version used for timing has the same weights.",
    "appF summary")

# ---------------- Appendix I tables ----------------
rep('''["GPTQ INT4, layers.1.mlp.down_proj replaced by RTN†","18.67","14.86"],''',
    '''["GPTQ INT4, layers.1.mlp.down_proj replaced by RTN†","18.67","14.86"],
 ["Same, pure INT4 (RTN codes and scales copied in)","not measured","14.86"],''', "table31 row")
rep("† Diagnostic model; the replaced matrix is stored in FP16, so this model is not purely INT4.",
    "† Diagnostic model; the replaced matrix is stored as FP16 values equal to the RTN INT4 weights. The pure-INT4 version has the same weights and file size as the other INT4 models (standard-protocol ppl 14.855).",
    "table31 cap")
rep('["H1","Mostly supported on the four Table 2 tasks (paired 95% CI includes 0; average −0.003). On the six-task average the 0.42-point loss is significant (Holm p = 0.006), driven mainly by BoolQ."],',
    '["H1","Mostly supported on the four Table 2 tasks (paired 95% CI includes 0; average −0.003). On the six-task average the 0.42-point loss is significant (Holm p = 0.01), driven mainly by BoolQ."],',
    "H1")
rep('["H3","Partly supported. AWQ lost less than RTN (average −0.021 vs −0.038, consistent across tasks); GPTQ did not (−0.043)."],',
    '["H3","Partly supported. AWQ lost less than RTN (average −0.021 vs −0.038, consistent across tasks). GPTQ as built did not (−0.043); with its one defective matrix replaced it lost −0.029 on the four tasks, and on the six-task average it tied RTN (+0.21 points, not significant; Section 4.3)."],',
    "H3")

# ---------------- checks ----------------
assert "Holm p = 0.006" not in src
assert "not pure INT4" not in src
i = src.find('H1("Abstract")'); chunk = src[i:src.find('H1("1 Introduction")')]
words = []
for m in re.finditer(r'para\("((?:[^"\\\\]|\\\\.)*)"\)', chunk):
    words.extend(ast.literal_eval('"' + m.group(1) + '"').split())
print("abstract words:", len(words))
assert len(words) <= 250, len(words)
P.write_text(src)
print("patched", P)
