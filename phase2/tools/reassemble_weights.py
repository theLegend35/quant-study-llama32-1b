"""Split or reassemble the Phase 2b INT4 weight .npz files for Google Drive uploads.

Chunk size is 100 MiB (100 * 1024 * 1024). Chunk names are <filename>.part000, .part001, ...
The reassembled SHA-256 of each .npz must match MANIFEST.json (written at extraction time).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

CHUNK_SIZE = 100 * 1024 * 1024  # 100 MiB
BASES = ("gptq-int4", "awq-int4", "gptq-int4-l1down-rtn")
SMALL_FILES = (
    "MANIFEST.json",
    "ref_gptq-int4.json",
    "ref_awq-int4.json",
    "ref_gptq-int4-l1down-rtn.json",
)
CHUNKS_MANIFEST_NAME = "chunks_manifest.json"


def sha256_file(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_stream(fh, buf=1 << 20):
    h = hashlib.sha256()
    n = 0
    while True:
        b = fh.read(buf)
        if not b:
            break
        n += len(b)
        h.update(b)
    return h.hexdigest(), n


def split_one(src: Path, dest_dir: Path, chunk_size=CHUNK_SIZE):
    chunks = []
    with open(src, "rb") as f:
        i = 0
        while True:
            data = f.read(chunk_size)
            if not data:
                break
            name = f"{src.name}.part{i:03d}"
            out = dest_dir / name
            with open(out, "wb") as w:
                w.write(data)
            chunks.append({"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            i += 1
    if not chunks:
        raise ValueError(f"{src} is empty")
    return chunks


def split_upload_folder(src_dir, dest_dir, chunk_size=CHUNK_SIZE):
    """Write chunks + copies of the small files + chunks_manifest.json into dest_dir. Returns the manifest dict."""
    src_dir, dest_dir = Path(src_dir), Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    file_manifest = json.loads((src_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    bases = {}
    for base in BASES:
        src = src_dir / f"{base}.npz"
        if not src.is_file():
            raise FileNotFoundError(src)
        expected = file_manifest[base]["sha256"].lower()
        got = sha256_file(src)
        if got != expected:
            raise ValueError(f"{src.name} sha256 {got} != MANIFEST.json {expected}")
        if src.stat().st_size != file_manifest[base]["bytes"]:
            raise ValueError(f"{src.name} size mismatch vs MANIFEST.json")
        chunks = split_one(src, dest_dir, chunk_size=chunk_size)
        bases[base] = {
            "filename": src.name,
            "bytes": src.stat().st_size,
            "sha256": expected,
            "n_chunks": len(chunks),
            "chunks": chunks,
        }
    for name in SMALL_FILES:
        p = src_dir / name
        if not p.is_file():
            raise FileNotFoundError(p)
        shutil.copy2(p, dest_dir / name)
    doc = {
        "chunk_size_bytes": chunk_size,
        "bases": bases,
        "small_files": list(SMALL_FILES),
    }
    (dest_dir / CHUNKS_MANIFEST_NAME).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def _missing_chunks(src_dir: Path, bases: dict):
    missing = []
    for info in bases.values():
        for ch in info["chunks"]:
            p = src_dir / ch["name"]
            if not p.is_file():
                missing.append(ch["name"])
            elif p.stat().st_size != ch["bytes"]:
                missing.append(f"{ch['name']} (size {p.stat().st_size}, expected {ch['bytes']})")
    return missing


def reassemble_from_chunks(src_dir, dest_dir, chunks_manifest=None, file_manifest=None):
    """Rebuild each .npz in dest_dir from <name>.npz.partNNN in src_dir.

    Verifies each chunk hash and the reassembled file hash against MANIFEST.json
    and chunks_manifest.json. Raises FileNotFoundError listing every missing or
    wrong-size chunk. Returns a dict of base -> dest path. Already-correct dest
    files are skipped.
    """
    src_dir, dest_dir = Path(src_dir), Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    if chunks_manifest is None:
        cmp = src_dir / CHUNKS_MANIFEST_NAME
        if not cmp.is_file():
            raise FileNotFoundError(f"missing {CHUNKS_MANIFEST_NAME} in {src_dir}")
        chunks_manifest = json.loads(cmp.read_text(encoding="utf-8"))
    elif isinstance(chunks_manifest, (str, Path)):
        chunks_manifest = json.loads(Path(chunks_manifest).read_text(encoding="utf-8"))
    if file_manifest is None:
        fp = src_dir / "MANIFEST.json"
        if not fp.is_file():
            raise FileNotFoundError(f"missing MANIFEST.json in {src_dir}")
        file_manifest = json.loads(fp.read_text(encoding="utf-8"))
    elif isinstance(file_manifest, (str, Path)):
        file_manifest = json.loads(Path(file_manifest).read_text(encoding="utf-8"))

    missing_small = [n for n in chunks_manifest.get("small_files", SMALL_FILES) if not (src_dir / n).is_file()]
    missing = _missing_chunks(src_dir, chunks_manifest["bases"])
    if missing or missing_small:
        lines = missing + [f"{n} (required small file)" for n in missing_small]
        raise FileNotFoundError(
            "Missing or wrong-size files ({n}) in {src}:\n  {lst}\n"
            "Upload these to MyDrive/quant-study-lora/weights2b/ and re-run this cell.".format(
                n=len(lines), src=src_dir, lst="\n  ".join(lines)
            )
        )

    out_paths = {}
    for base, info in chunks_manifest["bases"].items():
        expected = file_manifest[base]["sha256"].lower()
        if info["sha256"].lower() != expected:
            raise ValueError(f"{base}: chunks_manifest sha256 {info['sha256']} != MANIFEST.json {expected}")
        if info["bytes"] != file_manifest[base]["bytes"]:
            raise ValueError(f"{base}: size in chunks_manifest != MANIFEST.json")
        dest = dest_dir / info["filename"]
        if dest.is_file() and dest.stat().st_size == info["bytes"] and sha256_file(dest) == expected:
            print(f"[skip] {dest.name} already present and sha256 matches")
            out_paths[base] = dest
            continue
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        h = hashlib.sha256()
        n = 0
        with open(tmp, "wb") as w:
            for ch in info["chunks"]:
                chh = hashlib.sha256()
                cn = 0
                with open(src_dir / ch["name"], "rb") as r:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        chh.update(b)
                        h.update(b)
                        w.write(b)
                        cn += len(b)
                        n += len(b)
                if cn != ch["bytes"] or chh.hexdigest() != ch["sha256"]:
                    tmp.unlink(missing_ok=True)
                    raise ValueError(
                        f"chunk hash/size mismatch: {ch['name']} size={cn} (expected {ch['bytes']}) "
                        f"sha256={chh.hexdigest()} (expected {ch['sha256']})"
                    )
        got = h.hexdigest()
        if n != info["bytes"] or got != expected:
            tmp.unlink(missing_ok=True)
            raise ValueError(f"reassembled {dest.name} size={n} sha256={got}, expected {info['bytes']} {expected}")
        tmp.replace(dest)
        print(f"[ok]   {dest.name}  {n} bytes  sha256={got}")
        out_paths[base] = dest

    for name in chunks_manifest.get("small_files", SMALL_FILES):
        shutil.copy2(src_dir / name, dest_dir / name)
    # keep a copy of the chunks manifest next to the reassembled files
    shutil.copy2(src_dir / CHUNKS_MANIFEST_NAME, dest_dir / CHUNKS_MANIFEST_NAME)
    return out_paths
