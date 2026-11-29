"""Format phase1/stats/p1_paired_results.json into the Appendix B table rows."""
import json, math
SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
TN = {"arc_challenge":"ARC-C","arc_easy":"ARC-E","hellaswag":"HellaSwag","winogrande":"WinoGrande","boolq":"BoolQ","piqa":"PIQA"}
def sgn(x, d=2):
    s = f"{x:+.{d}f}"
    if s in ("+0.00", "-0.00"): s = "+0.00"
    return s.replace("-", "−")
def ci(lo, hi): return f"[{sgn(lo)}, {sgn(hi)}]"
def pb(p, at_floor=False):
    if at_floor: return "< 0.001"
    if p < 0.01: return f"{p:.3f}"
    return f"{p:.2f}"
def pholm_boot(p, at_floor):
    if at_floor: return "< 0.01"
    if p < 0.01: return f"{p:.3f}"
    return f"{p:.2f}"
def pm(p):
    if p >= 0.01: return f"{p:.2f}"
    if p >= 0.001: return f"{p:.3f}"
    if p >= 1e-4: return f"{p:.4f}" if False else "< 10" + str(-3).translate(SUP)
    e = math.floor(math.log10(p)) + 1
    return "< 10" + str(e).translate(SUP)

def main_rows(d, items):
    out=[]
    for r in items:
        m=r['mcnemar_pooled']
        out.append([r['name'],sgn(r['diff']),ci(r['lo'],r['hi']),pb(r['p'],r['p_at_floor']),pholm_boot(r['p_holm'],r['p_at_floor']),f"{m['a_only']}/{m['b_only']}",pm(r['mcnemar_p']),pm(r['mcnemar_p_holm'])])
    return out
def task_rows(per_task_by_name):
    out=[]
    for name,tasks in per_task_by_name:
        first=True
        for t in ["arc_challenge","arc_easy","hellaswag","winogrande","boolq","piqa"]:
            b=tasks[t]
            out.append([name if first else ' ',TN[t],sgn(b['diff']),ci(b['lo'],b['hi']),pb(b['p'],b['p_at_floor']),pm(b['mcnemar']['p'])]); first=False
    return out
