"""Split the sample into labeling batches containing ONLY review ID and text.

Annotators (human or LLM) never see recommendation, playtime or votes.
Batches are shuffled with a fixed seed so positive and negative reviews are mixed.

    python scripts/make_label_batches.py
Output: data/label_batches/batch_001.jsonl ... and batches_manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--batch-size", type=int)
    ap.add_argument("--max-chars", type=int)
    args = ap.parse_args()

    cfg = load_config(args.config)
    lcfg = cfg["labeling"]
    bs = args.batch_size or lcfg["batch_size"]
    max_chars = args.max_chars or lcfg["max_chars"]
    sample = pd.read_csv(project_path(cfg["paths"]["processed_dir"]) / "sample.csv",
                         dtype={"review_id": str})
    sample = sample.sample(frac=1, random_state=cfg["sampling"]["seed"])

    out_dir = project_path(cfg["paths"]["batches_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("batch_*.jsonl"):
        old.unlink()

    prompt_text = project_path(lcfg["prompt_file"]).read_text(encoding="utf-8")
    manifest = {"prompt_version": lcfg["prompt_version"],
                "prompt_sha256": hashlib.sha256(prompt_text.encode()).hexdigest(),
                "max_chars": max_chars, "batch_size": bs, "batches": []}
    rows = sample.to_dict("records")
    n_trunc = 0
    for b, start in enumerate(range(0, len(rows), bs), 1):
        name = f"batch_{b:03d}.jsonl"
        with open(out_dir / name, "w", encoding="utf-8") as f:
            for r in rows[start:start + bs]:
                text = str(r["review"])
                truncated = len(text) > max_chars
                n_trunc += truncated
                f.write(json.dumps({"review_id": r["review_id"],
                                    "text": text[:max_chars] + (" [...]" if truncated else "")},
                                   ensure_ascii=False) + "\n")
        manifest["batches"].append({"file": name, "n": len(rows[start:start + bs])})
    manifest["n_reviews"] = len(rows)
    manifest["n_truncated"] = n_trunc
    (out_dir / "batches_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Wrote {len(manifest['batches'])} batches ({len(rows)} reviews, "
          f"{n_trunc} truncated at {max_chars} chars) to {out_dir}")


if __name__ == "__main__":
    main()
