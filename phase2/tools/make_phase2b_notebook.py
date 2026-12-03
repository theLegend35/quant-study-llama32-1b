"""Generate phase2/lora_phase2b_gptq_awq.ipynb from phase2/lora_phase2.ipynb (unchanged) + the tools in this folder.
Run from the repo root:  python phase2/tools/make_phase2b_notebook.py
The generated notebook changes only: the base list (3 new bases whose frozen weights come from the folded IR codes+scales),
eval batch size 11, a single log_samples evaluation pass, file names (so the existing Phase 2 results are not overwritten),
and added pre-training checks. Training recipe cells are copied verbatim."""
import json, copy, uuid, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
nb = json.load(open(os.path.join(ROOT, "phase2", "lora_phase2.ipynb")))
C = nb["cells"]
src = lambda i: "".join(C[i]["source"])
def md(text): return {"cell_type": "markdown", "id": uuid.uuid4().hex[:8], "metadata": {}, "source": text.splitlines(True)}
def code(text): return {"cell_type": "code", "id": uuid.uuid4().hex[:8], "metadata": {}, "execution_count": None, "outputs": [], "source": text.splitlines(True)}
def keep(i): c = copy.deepcopy(C[i]); c["outputs"] = [] if c["cell_type"] == "code" else c.get("outputs", []); 
def kp(i):
    c = copy.deepcopy(C[i])
    if c["cell_type"] == "code": c["outputs"] = []; c["execution_count"] = None
    return c
def rep(text, old, new):
    assert old in text, old[:60]
    return text.replace(old, new)

EXPECTED = json.load(open(os.path.join(ROOT, "results", "data_subset.json")))
SHA, NTOK = EXPECTED["sha1"], EXPECTED["train_tokens"]
io_src = open(os.path.join(HERE, "ov_int4_io.py")).read()
chk_src = open(os.path.join(HERE, "ir_logits_check.py")).read()

out = []
out.append(md("""# Phase 2b: LoRA on GPTQ INT4, AWQ INT4 and patched-GPTQ INT4 (Llama-3.2-1B)

**Pre-registered** in `phase2/stats/PREREGISTRATION_lora_gptq_awq.md` (committed before any run). Same recipe as `lora_phase2.ipynb` (r=16, alpha=32, dropout 0.05, q/k/v/o, 1 epoch Dolly subset, seeds 0-2); only the frozen base differs.

**Grid (12 cells):** 3 new bases x (1 no-LoRA evaluation + 3 LoRA seeds): `gptq-int4`, `awq-int4`, `gptq-int4-l1down-rtn` (GPTQ with only `layers.1.mlp.down_proj` replaced by RTN).

**Frozen bases:** the integer codes and FP16 scales were constant-folded out of the Phase 1 OpenVINO IRs on the laptop (`phase2/tools/extract_ov_int4.py`) and are dequantized here, so the weight values are exactly the Phase 1 values. Nothing is re-quantized on Colab.

**Before running (upload to `MyDrive/quant-study-lora/weights2b/`):** the contents of `UPLOAD_CHUNKS` — the ~100 MiB parts (`<name>.npz.part000`, ...), `chunks_manifest.json`, `MANIFEST.json`, and `ref_<base>.json` for each base. A cell after Drive mount reassembles each `.npz` onto `/content/weights2b/` and checks the SHA-256 against `MANIFEST.json`.
Accept the Llama licence with your own account and keep the token in the Colab secret `HF_TOKEN` (never paste it in a cell).
**Order:** run top to bottom; the pre-training checks (section 5c/6) must pass before the training cell. Evaluation uses batch size **11** and logs per-question results in one pass."""))
out += [kp(1), kp(2), kp(3), kp(4)]
c5 = src(5)
c5 = rep(c5, '"bases": ["fp16", "int8-rtn", "int4-rtn"],', '"bases": ["gptq-int4", "awq-int4", "gptq-int4-l1down-rtn"],   # Phase 2b (pre-registered)')
c5 = rep(c5, '"eval_batch_size": "auto",', '"eval_batch_size": 11,')
c5 = rep(c5, '    "drive_root": "/content/drive/MyDrive/quant-study-lora",', '    "drive_root": "/content/drive/MyDrive/quant-study-lora",\n    "weights_subdir": "weights2b",     # folded IR codes + scales (npz), MANIFEST.json, reference logits')
c5 += '\nEXPECTED_DATA_SHA1 = "%s"\nEXPECTED_TRAIN_TOKENS = %d\n' % (SHA, NTOK)
c5k = kp(5); c5k["source"] = c5.splitlines(True)
reasm_src = open(os.path.join(HERE, "reassemble_weights.py")).read()
reasm_md = md(
    "## 3b. Reassemble the weight chunks onto the Colab disk\n"
    "The three `.npz` files are each about 730 MiB and failed to upload in one piece, so they were split into ~100 MiB binary parts (`gptq-int4.npz.part000`, ...). Upload **everything** in `UPLOAD_CHUNKS` to `MyDrive/quant-study-lora/weights2b/`: the parts, `chunks_manifest.json`, `MANIFEST.json`, and the three `ref_*.json` files.\n"
    "This cell writes the reassembled `.npz` files to `/content/weights2b/`, checks each SHA-256 against `MANIFEST.json`, and copies the small files there too. If a part is missing, it lists the names and stops. The rest of the notebook reads those local files."
)
reasm_cell = (
    "from pathlib import Path as _P\n"
    "import sys\n"
    "_P('/content/tools').mkdir(parents=True, exist_ok=True)\n"
    "_P('/content/tools/reassemble_weights.py').write_text(%r)\n"
    "if '/content/tools' not in sys.path:\n"
    "    sys.path.insert(0, '/content/tools')\n"
    "import reassemble_weights as rw\n"
    "\n"
    "DRIVE_WEIGHTS = _P(CONFIG['drive_root']) / CONFIG['weights_subdir']\n"
    "WEIGHTS_DIR = _P('/content/weights2b')\n"
    "print('reading chunks from', DRIVE_WEIGHTS)\n"
    "print('writing .npz to', WEIGHTS_DIR)\n"
    "rw.reassemble_from_chunks(DRIVE_WEIGHTS, WEIGHTS_DIR)\n"
    "print('WEIGHTS_DIR ->', WEIGHTS_DIR)\n"
) % reasm_src
out += [c5k, kp(6), kp(7), reasm_md, code(reasm_cell), kp(8), kp(9), kp(10)]
c11 = kp(11); out.append(c11)
out.append(md("## 5b. Frozen bases from the folded IR codes and scales (replaces `load_base` for the three new bases)\nThe two modules below are the same files as `phase2/tools/ov_int4_io.py` and `phase2/tools/ir_logits_check.py` (inlined so the notebook is self-contained)."))
out.append(code("from pathlib import Path as _P\n_P('/content/tools').mkdir(exist_ok=True)\n_P('/content/tools/ov_int4_io.py').write_text(%r)\n_P('/content/tools/ir_logits_check.py').write_text(%r)\nimport sys\nif '/content/tools' not in sys.path: sys.path.insert(0, '/content/tools')\nimport ov_int4_io, ir_logits_check\nprint('tools written')\n" % (io_src, chk_src)))
out.append(code('''import hashlib
# WEIGHTS_DIR is /content/weights2b, set by the reassembly cell (section 3b).
if "WEIGHTS_DIR" not in globals() or not (WEIGHTS_DIR / "MANIFEST.json").exists():
    raise RuntimeError("run the 'reassemble the weight chunks' cell first (section 3b)")
NEW_BASES = list(CONFIG["bases"])
MANIFEST = json.loads((WEIGHTS_DIR / "MANIFEST.json").read_text())      # {base: {"sha256":..., "bytes":...}} from the laptop
_sha_cache = {}
def weights_sha256(base):
    if base not in _sha_cache:
        h = hashlib.sha256()
        with open(WEIGHTS_DIR / f"{base}.npz", "rb") as f:
            for ch in iter(lambda: f.read(1 << 24), b""): h.update(ch)
        _sha_cache[base] = h.hexdigest()
    return _sha_cache[base]

_orig_load_base = load_base
def load_base(base, cfg=CONFIG, device=DEVICE):
    """New bases: HF FP32 checkpoint (for norms/config) + dequantized IR codes*scales, then FP16 on the GPU (same pipeline as RTN)."""
    if base not in NEW_BASES:
        return _orig_load_base(base, cfg, device)
    model = AutoModelForCausalLM.from_pretrained(cfg["model_id"], dtype=torch.float32, low_cpu_mem_usage=True)
    npz = np.load(WEIGHTS_DIR / f"{base}.npz")
    done = ov_int4_io.apply_weights_to_hf(model, npz, verbose=False)
    stats = [{"weights_file": f"{base}.npz", "sha256": weights_sha256(base), "n_tensors_set": sum(1 for _, s in done if s == "set"),
              "n_norm_overrides": sum(1 for _, s in done if s == "norm")}]
    model.to(device)
    if device == "cuda":
        model.half()
    model.requires_grad_(False)
    model.config.use_cache = False
    model.eval()
    return model, stats
print("bases:", NEW_BASES)
'''))
out.append(md("## 5c. Pre-training base checks (pre-registration, checks 1, 3 and 6)\nCheck 1 (round trip against the IR) was done on the laptop; here the file hashes must match `MANIFEST.json`. Check 3 compares logits from the HF model built from these files with the reference logits of the OpenVINO IR (top-1 agreement >= 98%, mean |dNLL| < 0.05 nats). All three must print `PASS` before any training."))
out.append(code('''import argparse
check_results = {}
for base in NEW_BASES:
    sha = weights_sha256(base)
    assert sha == MANIFEST[base]["sha256"], f"{base}: file hash differs from MANIFEST (corrupt/partial upload?)"
    r = ir_logits_check.run_hf(argparse.Namespace(weights=str(WEIGHTS_DIR / f"{base}.npz"), ref=str(WEIGHTS_DIR / f"ref_{base}.json"),
                               model=CONFIG["model_id"], dtype="float16" if DEVICE == "cuda" else "float32", device=DEVICE,
                               out=str(DRIVE / f"logits_check_{base}.json")))
    check_results[base] = r["PASS"]; free_memory()
print({b: ("PASS" if p else "FAIL") for b, p in check_results.items()})
assert all(check_results.values()), "a base failed the logits check: do NOT train; find the cause first"
'''))
out += [kp(12), kp(13), kp(14), kp(15)]
c16 = code('''# Sanity (pre-registration check 5): WikiText-2 word perplexity, 20 docs, 2048 windows (the laptop values are full-split OpenVINO numbers).
LAPTOP_PPL = {"gptq-int4": 423.7, "awq-int4": 14.89, "gptq-int4-l1down-rtn": 14.86}
sanity_path = DRIVE / "sanity_wikitext_2b.json"
if sanity_path.exists():
    sanity2 = json.loads(sanity_path.read_text())
else:
    sanity2 = {}
    tok = load_tokenizer()
    for base in NEW_BASES:
        model, _ = load_base(base)
        t0 = time.time()
        sanity2[base] = wikitext_ppl(model, tok); sanity2[base]["seconds"] = round(time.time() - t0, 1)
        del model; free_memory()
    sanity2["config"] = {k: CONFIG[k] for k in ("sanity_wikitext_docs", "sanity_max_length", "eval_add_bos")}
    write_json(sanity_path, sanity2)
for base in NEW_BASES:
    print(f"{base:22s} Colab word ppl = {sanity2[base]['word_perplexity']:.2f}   (laptop OpenVINO, full split: {LAPTOP_PPL[base]})")
print("A very high GPTQ value is expected (no-BOS rolling windows, Section 4.3); patched GPTQ and AWQ should be near each other.")
''')
out += [md("### 6b. Phase 2b sanity: WikiText perplexity of the three new bases\nThe helper above is reused. GPTQ is expected to be very high (rolling windows without BOS); the pre-registration reports these numbers next to the laptop values and does not tune anything to them."), c16]
out += [kp(17), kp(18)]
out.append(code(rep(rep(src(19), 'write_json(DRIVE / "data_subset.json", subset_ids)',
    'assert subset_ids["sha1"] == EXPECTED_DATA_SHA1 and subset_ids["train_tokens"] == EXPECTED_TRAIN_TOKENS, "Dolly subset differs from the one used for the existing runs"\nif not (DRIVE / "data_subset.json").exists(): write_json(DRIVE / "data_subset.json", subset_ids)'), "", "")))
out += [kp(20), kp(21)]
out.append(md("## 8b. Smoke test (pre-registration check 6): 50 optimizer steps per base, seed 99, discarded\nLoss and gradient norm must be finite. This does not count as a run."))
out.append(code('''import shutil, pandas as pd
smoke_ds = train_ds.select(range(800))     # 800 examples / effective batch 16 = 50 steps
smoke_ok = {}
for base in NEW_BASES:
    d = Path("/content/smoke") / base
    s = train_one(base, 99, smoke_ds, holdout_ds, subset_ids, tok, out_dir=d)
    log = pd.read_csv(d / "train_log.csv")
    smoke_ok[base] = bool(np.isfinite(log[["loss", "grad_norm"]].to_numpy()).all()) and len(log) >= 4
    print(base, "steps", s["global_steps"], "final loss", round(float(log.loss.iloc[-1]), 3), "max grad_norm", round(float(log.grad_norm.max()), 2), "finite:", smoke_ok[base])
    shutil.rmtree(d, ignore_errors=True)
assert all(smoke_ok.values()), "non-finite loss/grad in the smoke test: do NOT start the grid"
'''))
out += [kp(22), kp(23)]
out.append(md("## 10. Evaluation (single pass, batch size 11, per-question logs)\nFor each of the 12 new cells (3 no-LoRA bases, then 9 adapters) lm-eval runs once with `log_samples=True`. Scores go to `eval/<name>.json` and per-question correctness to `eval_samples/<name>.json.gz` (the format `stats/paired_bootstrap.py` reads). An existing file means done, skip. About 17-20 min per model on a T4."))
out.append(code('''import gzip
from peft import PeftModel
import lm_eval
EVAL_DIR = DRIVE / "eval"; SAMPLE_DIR = DRIVE / "eval_samples"
EVAL_DIR.mkdir(parents=True, exist_ok=True); SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
assert CONFIG["eval_batch_size"] == 11

def eval_jobs(cfg=CONFIG):
    jobs = [(f"{b}-nolora", b, None) for b in cfg["bases"]]
    for b in cfg["bases"]:
        for s in cfg["seeds"]:
            jobs.append((run_name(b, s), b, run_dir(b, s)))
    return jobs

tok = load_tokenizer()
for name, base, adir in eval_jobs():
    dest_s, dest_e = SAMPLE_DIR / f"{name}.json.gz", EVAL_DIR / f"{name}.json"
    if dest_s.exists() and dest_e.exists():
        print(f"[skip] {name}"); continue
    if adir is not None and not is_done(adir):
        print(f"[wait] {name}: adapter not trained yet"); continue
    print(f"[eval] {name} ...", flush=True); t0 = time.time()
    model, _ = load_base(base)
    if adir is not None:
        model = PeftModel.from_pretrained(model, str(adir), is_trainable=False); model.eval()
    lm = make_lm(model, tok)
    out = lm_eval.simple_evaluate(model=lm, tasks=CONFIG["eval_tasks"], num_fewshot=CONFIG["eval_num_fewshot"],
                                  limit=CONFIG["eval_limit"], log_samples=True, bootstrap_iters=0)
    secs = time.time() - t0
    metrics, per = {}, {}
    for task, metric in TASK_METRIC.items():
        r = out["results"][task]
        rows = sorted(out["samples"][task], key=lambda s: s["doc_id"])
        per[task] = {"metric": metric, "doc_id": [int(s["doc_id"]) for s in rows], "correct": [int(round(float(s[metric]))) for s in rows]}
        metrics[task] = {"metric": metric, "value": sum(per[task]["correct"]) / len(rows), "lm_eval_value": r[f"{metric},none"]}
        print(f"   {task:13s} n={len(rows):5d} acc={metrics[task]['value']:.4f}")
    with gzip.open(dest_s, "wt") as f:
        json.dump({"name": name, "base": base, "adapter": str(adir) if adir else None, "lm_eval_version": lm_eval.__version__,
                   "eval_batch_size": CONFIG["eval_batch_size"], "per_task": per}, f)
    write_json(dest_e, {"base": base, "adapter": str(adir) if adir else None, "metrics": metrics, "eval_seconds": round(secs, 1),
                        "lm_eval_version": lm_eval.__version__, "eval_batch_size": CONFIG["eval_batch_size"], "add_bos": CONFIG["eval_add_bos"], "env": env_info()})
    del lm, model; free_memory()
    print(f"[done] {name} in {secs/60:.1f} min", flush=True)
'''))
out.append(kp(27))
c28 = src(28)
for a, b in [('"results_table.csv"', '"results_table_2b.csv"'), ('"results_long.csv"', '"results_long_2b.csv"'), ('"results_table.md"', '"results_table_2b.md"'),
             ('"training_summary.csv"', '"training_summary_2b.csv"')]:
    c28 = rep(c28, a, b)
c28 = rep(c28, 'print("Saved results_table.csv / results_long.csv / results_table.md / training_summary.csv to", DRIVE)',
          'print("Saved *_2b tables to", DRIVE)')
k28 = kp(28); k28["source"] = c28.splitlines(True); out.append(k28)
out += [kp(31), kp(32)]
nb["cells"] = out
for c in nb["cells"]:
    c.setdefault("id", uuid.uuid4().hex[:8])
ids = [c["id"] for c in nb["cells"]]; assert len(ids) == len(set(ids))
dst = os.path.join(ROOT, "phase2", "lora_phase2b_gptq_awq.ipynb")
json.dump(nb, open(dst, "w"), indent=1)
print("wrote", dst, len(out), "cells")
