"""OPTIONAL: label batches through the Anthropic API instead of in a Claude chat.

Needs `pip install anthropic` and ANTHROPIC_API_KEY in the environment.
Skips batches that already have a valid label file, so reruns never pay twice.

    python scripts/label_with_api.py                 # all batches
    python scripts/label_with_api.py --batches batch_001.jsonl --model claude-haiku-5-5
Output: data/labels/<batch>.labels.jsonl and <batch>.meta.json (model, tokens, time)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402
from src.labels import read_jsonl, validate  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--model")
    ap.add_argument("--batches", nargs="*")
    ap.add_argument("--max-tokens", type=int, default=16000)
    args = ap.parse_args()

    try:
        import anthropic
    except ImportError:
        sys.exit("pip install anthropic")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY first.")

    cfg = load_config(args.config)
    lcfg = cfg["labeling"]
    model = args.model or lcfg["model"]
    system = project_path(lcfg["prompt_file"]).read_text(encoding="utf-8")
    bdir = project_path(cfg["paths"]["batches_dir"])
    ldir = project_path(cfg["paths"]["labels_dir"])
    ldir.mkdir(parents=True, exist_ok=True)
    names = args.batches or sorted(p.name for p in bdir.glob("batch_*.jsonl"))
    client = anthropic.Anthropic()

    for name in names:
        out = ldir / name.replace(".jsonl", ".labels.jsonl")
        batch = read_jsonl(bdir / name)
        if out.exists():
            done = read_jsonl(out)
            if len(done) == len(batch) and not any(validate(x) for x in done):
                print(f"{name}: already labeled, skipping")
                continue
        user = "Label these reviews:\n" + "\n".join(json.dumps(r, ensure_ascii=False) for r in batch)
        t0 = time.time()
        msg = client.messages.create(
            model=model, max_tokens=args.max_tokens, temperature=0,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}])
        text = "".join(b.text for b in msg.content if b.type == "text")
        labels = [json.loads(l) for l in text.splitlines() if l.strip().startswith("{")]
        bad = [(x.get("review_id"), validate(x)) for x in labels if validate(x)]
        ids_in = {r["review_id"] for r in batch}
        ids_out = {x.get("review_id") for x in labels}
        with open(out, "w", encoding="utf-8") as f:
            for x in labels:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        meta = {"batch": name, "model": msg.model, "prompt_version": lcfg["prompt_version"],
                "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens,
                "seconds": round(time.time() - t0, 1),
                "utc": datetime.now(timezone.utc).isoformat(),
                "n_invalid": len(bad), "missing_ids": sorted(ids_in - ids_out)}
        (ldir / name.replace(".jsonl", ".meta.json")).write_text(json.dumps(meta, indent=2))
        print(f"{name}: {len(labels)} labels, {len(bad)} invalid, "
              f"{len(meta['missing_ids'])} missing, tokens in/out "
              f"{meta['input_tokens']}/{meta['output_tokens']}")


if __name__ == "__main__":
    main()
