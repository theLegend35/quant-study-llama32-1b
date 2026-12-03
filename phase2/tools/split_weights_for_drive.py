"""Split the three Phase 2b .npz files in UPLOAD_TO_DRIVE into ~100 MiB chunks for a browser Drive upload.

Example (laptop):
  python split_weights_for_drive.py ^
      C:\\Users\\dhruv\\quant-study\\lora2\\UPLOAD_TO_DRIVE ^
      C:\\Users\\dhruv\\quant-study\\lora2\\UPLOAD_CHUNKS
"""
import argparse
import shutil
import tempfile
from pathlib import Path

from reassemble_weights import (
    BASES,
    CHUNKS_MANIFEST_NAME,
    reassemble_from_chunks,
    sha256_file,
    split_upload_folder,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src_dir")
    ap.add_argument("dest_dir")
    args = ap.parse_args()
    src, dest = Path(args.src_dir), Path(args.dest_dir)
    print(f"splitting from {src} -> {dest}", flush=True)
    doc = split_upload_folder(src, dest)
    n_chunks = sum(b["n_chunks"] for b in doc["bases"].values())
    print(f"wrote {n_chunks} chunks + {len(doc['small_files'])} small files + {CHUNKS_MANIFEST_NAME}", flush=True)

    tmp = Path(tempfile.mkdtemp(prefix="weights2b_reasm_"))
    try:
        print(f"verifying reassembly in {tmp}", flush=True)
        reassemble_from_chunks(dest, tmp)
        for base in BASES:
            a, b = src / f"{base}.npz", tmp / f"{base}.npz"
            ha, hb = sha256_file(a), sha256_file(b)
            if ha != hb:
                raise SystemExit(f"VERIFY FAIL {base}: {ha} != {hb}")
            print(f"verify {base}: sha256 {ha} matches original", flush=True)
        print("all reassembled sha256 match the originals and MANIFEST.json", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=False)
        print(f"deleted temp {tmp}", flush=True)


if __name__ == "__main__":
    main()
