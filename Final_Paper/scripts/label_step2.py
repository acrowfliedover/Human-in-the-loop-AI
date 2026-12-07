"""Step 2 labeling: how much the story drives each review, and why.

Input: data/processed/step2_reviews.csv (scripts/select_step2.py; 450 story-related reviews per
game and side). The LLM reads each review's ID, Steam recommendation and text (no game name,
playtime or votes) and returns, with prompts/<version>.txt (version from step2.prompt in the
config, or --prompt):

  story_weight       integer 1-10 (v2: share of the review about the story, in tenths), or -1
                     when the reviewer's story opinion goes against their recommendation
  story_reason       one main reason: general (v2 only) / craft / agency / emotional /
                     expectations / completeness / values / other
  reason_other       the model's own short reason (<= 6 words) when story_reason is "other",
                     otherwise ""
  evidence           exact excerpt, at most 20 words
  weight_confidence  integer 1-10
  reason_confidence  integer 1-10

    python scripts/label_step2.py --pilot 100     # first N reviews (shuffled order), to check
    python scripts/label_step2.py                 # all of step2_reviews.csv
    python scripts/label_step2.py --merge-only    # rebuild the outputs from saved labels

Needs OPENAI_API_KEY in your own terminal (or --provider anthropic). Resumable: finished
batches are skipped on a rerun. Every reply must contain exactly the requested IDs with values
in range; otherwise the request is split and retried. After the batches, any label whose
evidence is not found in its own review is labeled again on its own (recheck.jsonl).
Output: data/labels/<version>/<model>/batch_XXXX.jsonl (+ .meta.json), recheck.jsonl
        data/processed/step2_labeled_<v1|v2>.csv / .xlsx    step2_reviews + the labels
        results/step2_label_summary_<v1|v2>.json            distributions by game and side
        (--pilot adds _pilot). A pilot's batches are the first batches of the full run, so the
        full run reuses them and they are not paid for twice.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.config import load_config, project_path  # noqa: E402
from screen_with_api import DEFAULT_MODELS, cue_ok, make_caller  # noqa: E402

WEIGHTS = [-1] + list(range(1, 11))
REASONS = ["general", "craft", "agency", "emotional", "expectations", "completeness", "values",
           "other"]  # "general" added in story_label_v2
CONF = list(range(1, 11))
FIELDS = ["story_weight", "story_reason", "reason_other", "evidence", "weight_confidence",
          "reason_confidence"]
SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "review_id": {"type": "string"},
                    "story_weight": {"type": "integer", "enum": WEIGHTS},
                    "story_reason": {"type": "string", "enum": REASONS},
                    "reason_other": {"type": "string"},
                    "evidence": {"type": "string"},
                    "weight_confidence": {"type": "integer", "enum": CONF},
                    "reason_confidence": {"type": "integer", "enum": CONF},
                },
                "required": ["review_id"] + FIELDS,
                "additionalProperties": False,
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}


def check_label(x: dict) -> str | None:
    """Return a problem description, or None if the label is valid."""
    if x.get("story_weight") not in WEIGHTS or isinstance(x.get("story_weight"), bool):
        return f"story_weight {x.get('story_weight')!r}"
    if x.get("story_reason") not in REASONS:
        return f"story_reason {x.get('story_reason')!r}"
    other = x.get("reason_other")
    if not isinstance(other, str):
        return "reason_other missing"
    if x["story_reason"] == "other" and not (1 <= len(other.split()) <= 8):
        return "reason_other must name the reason when story_reason is other"
    if x["story_reason"] != "other" and other.strip():
        return "reason_other must be empty unless story_reason is other"
    for k in ("weight_confidence", "reason_confidence"):
        if x.get(k) not in CONF or isinstance(x.get(k), bool):
            return f"{k} {x.get(k)!r}"
    ev = x.get("evidence")
    if not isinstance(ev, str) or not ev.strip() or len(ev.split()) > 25:
        return "evidence missing or too long"
    return None


def label_once(call, system: str, rows: list[dict]) -> tuple[list, dict]:
    user = "Label these reviews:\n" + "\n".join(
        json.dumps({"review_id": r["review_id"], "recommendation": r["recommendation"],
                    "text": r["review"]}, ensure_ascii=False) for r in rows)
    text, info = call(system=system, user=user, schema=SCHEMA, name="story_label")
    labels = json.loads(text)["labels"]
    want = sorted(r["review_id"] for r in rows)
    got = sorted(str(x["review_id"]) for x in labels)
    if got != want:
        raise ValueError(f"ids differ: {len(got)} returned for {len(want)}")
    bad = [(x["review_id"], p) for x in labels if (p := check_label(x))]
    if bad:
        raise ValueError(f"invalid labels: {bad[:3]}")
    return labels, info


def label_rows(call, system, rows, depth=0) -> tuple[list, list, list]:
    """Label rows; on a bad reply, split in half and retry. Returns (labels, infos, failures)."""
    try:
        labels, info = label_once(call, system, rows)
        return labels, [info], []
    except (ValueError, KeyError, TypeError) as e:
        if len(rows) == 1:
            if depth < 4:
                return label_rows(call, system, rows, depth + 1)
            return [], [], [{"review_id": rows[0]["review_id"], "error": str(e)[:300]}]
        mid = len(rows) // 2
        a = label_rows(call, system, rows[:mid], depth + 1)
        b = label_rows(call, system, rows[mid:], depth + 1)
        return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def run_batch(call, meta_base: dict, system, rows, out: Path) -> dict:
    t0 = time.time()
    labels, infos, failures = label_rows(call, system, rows)
    with open(out, "w", encoding="utf-8") as f:
        for x in labels:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    meta = {**meta_base, "batch": out.name, "models": sorted({i["model"] for i in infos}),
            "n_requests": len(infos), "n_reviews": len(rows), "n_labeled": len(labels),
            "failures": failures, "input_tokens": sum(i["input_tokens"] for i in infos),
            "output_tokens": sum(i["output_tokens"] for i in infos),
            "seconds": round(time.time() - t0, 1), "utc": datetime.now(timezone.utc).isoformat()}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def recheck(call, system, rows: pd.DataFrame, label_dir: Path, workers: int) -> None:
    """Label again, one review per request, every label whose evidence is not in its review."""
    out = label_dir / "recheck.jsonl"
    done = {x["review_id"] for x in read_jsonl(out)}
    recs = {r["review_id"]: r for r in rows.to_dict("records")}
    batch = {}
    for p in sorted(label_dir.glob("batch_*.jsonl")):
        batch.update({str(x["review_id"]): x for x in read_jsonl(p)})
    bad = [rid for rid, x in batch.items()
           if rid in recs and rid not in done and not cue_ok(x["evidence"], recs[rid]["review"])]
    print(f"evidence check: {len(bad)} label(s) with evidence not found in their own review"
          + (", re-labeling each on its own" if bad else ""))
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(label_rows, call, system, [recs[rid]]): rid for rid in bad}
        for fut in as_completed(futs):
            rid = futs[fut]
            try:
                labels, infos, _ = fut.result()
            except Exception as e:  # keep the batch answer; retried on the next run
                print(f"  {rid}: recheck failed ({type(e).__name__}), keeping the batch label")
                continue
            if labels:
                results.append({**labels[0], "review_id": rid, "rechecked": True,
                                **{f"batch_{k}": batch[rid][k] for k in FIELDS},
                                "input_tokens": sum(i["input_tokens"] for i in infos),
                                "output_tokens": sum(i["output_tokens"] for i in infos)})
    with open(out, "a", encoding="utf-8") as f:
        for x in results:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    if results:
        print(f"  re-labeled {len(results)}")


def merge(cfg, rows: pd.DataFrame, label_dir: Path, pilot: bool, meta: dict) -> None:
    reasons = REASONS if meta["prompt_version"] != "story_label_v1" else REASONS[1:]
    labels = []
    for p in sorted(label_dir.glob("batch_*.jsonl")) + [label_dir / "recheck.jsonl"]:
        labels += read_jsonl(p)
    lab = pd.DataFrame(labels, columns=["review_id"] + FIELDS + ["rechecked"])
    lab["review_id"] = lab["review_id"].astype(str)
    lab["rechecked"] = lab["rechecked"].fillna(False).astype(bool)
    lab = lab.drop_duplicates("review_id", keep="last")
    m = rows.merge(lab, on="review_id", how="left")
    m["rechecked"] = m["rechecked"].fillna(False).astype(bool)
    m["evidence_found"] = [cue_ok(e, t) if isinstance(e, str) else None
                           for e, t in zip(m["evidence"], m["review"])]

    proc = project_path(cfg["paths"]["processed_dir"])
    res = project_path(cfg["paths"]["results_dir"])
    sfx = "_" + meta["prompt_version"].rsplit("_", 1)[-1] + ("_pilot" if pilot else "")
    m.to_csv(proc / f"step2_labeled{sfx}.csv", index=False)
    cols = ["sample_id", "game", "recommendation", "story_weight", "story_reason",
            "reason_other", "weight_confidence", "reason_confidence", "evidence", "review"]
    m[cols].to_excel(proc / f"step2_labeled{sfx}.xlsx", index=False)

    done = m[m["story_weight"].notna()].copy()
    done["story_weight"] = done["story_weight"].astype(int)

    def describe(g: pd.DataFrame) -> dict:
        w = g["story_weight"]
        scored = w[w > 0]
        return {"n": int(len(g)), "n_opposed": int((w == -1).sum()),
                "share_opposed": round(float((w == -1).mean()), 3) if len(g) else None,
                "mean_weight_excl_opposed": round(float(scored.mean()), 2) if len(scored) else None,
                "weight_counts": {str(k): int((w == k).sum()) for k in WEIGHTS},
                "reason_counts": {r: int((g["story_reason"] == r).sum()) for r in reasons},
                "other_reasons": (g.loc[g["story_reason"] == "other", "reason_other"]
                                  .str.strip().str.lower().value_counts().head(30).to_dict()),
                "mean_weight_confidence": round(float(g["weight_confidence"].mean()), 2),
                "mean_reason_confidence": round(float(g["reason_confidence"].mean()), 2)}

    summary = {**meta, "n_reviews": int(len(m)), "n_labeled": int(len(done)),
               "n_rechecked": int(m["rechecked"].sum()),
               "n_evidence_not_found": int((m["evidence_found"] == False).sum()),  # noqa: E712
               "overall": describe(done),
               "by_recommendation": {r: describe(g) for r, g in done.groupby("recommendation")},
               "by_game": {game: {r: describe(gg) for r, gg in g.groupby("recommendation")}
                           for game, g in done.groupby("game", sort=False)}}
    res.mkdir(parents=True, exist_ok=True)
    (res / f"step2_label_summary{sfx}.json").write_text(json.dumps(summary, indent=2),
                                                         encoding="utf-8")
    o = summary["overall"]
    print(f"\nlabeled {summary['n_labeled']}/{summary['n_reviews']}, rechecked "
          f"{summary['n_rechecked']}, evidence not found {summary['n_evidence_not_found']}")
    print(f"story_weight counts: {o['weight_counts']}")
    print(f"opposed (-1): {o['n_opposed']} ({o['share_opposed']}), mean weight otherwise "
          f"{o['mean_weight_excl_opposed']}")
    print(f"story_reason counts: {o['reason_counts']}")
    if o["other_reasons"]:
        print(f"'other' reasons given: {o['other_reasons']}")
    print(f"mean confidence: weight {o['mean_weight_confidence']}, reason "
          f"{o['mean_reason_confidence']}")
    for rec, d in summary["by_recommendation"].items():
        print(f"  {rec}: n {d['n']}, opposed {d['n_opposed']}, mean weight "
              f"{d['mean_weight_excl_opposed']}, reasons {d['reason_counts']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--provider", choices=["openai", "anthropic"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--prompt", default=None, help="prompt version in prompts/")
    ap.add_argument("--effort", default=None, help="reasoning effort (low/medium/high)")
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--pilot", type=int, help="only the first N reviews (in shuffled order)")
    ap.add_argument("--merge-only", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    s2 = cfg["step2"]
    lcfg = cfg["labeling"]
    provider = args.provider or lcfg.get("provider", "openai")
    model = args.model or (lcfg["model"] if lcfg.get("provider") == provider
                           else DEFAULT_MODELS[provider])
    version = args.prompt or s2.get("prompt", "story_label_v2")
    effort = args.effort or s2.get("effort", "medium")
    batch_size = args.batch_size or int(s2.get("batch_size", 20))
    system = project_path(f"prompts/{version}.txt").read_text(encoding="utf-8")
    if not system.startswith(f"PROMPT VERSION: {version}\n"):
        sys.exit(f"prompts/{version}.txt does not start with its version header")
    label_dir = project_path(cfg["paths"]["labels_dir"]) / version / model
    label_dir.mkdir(parents=True, exist_ok=True)

    rows = pd.read_csv(project_path(cfg["paths"]["processed_dir"]) / "step2_reviews.csv",
                       dtype={"review_id": str})
    # step 1 columns, renamed so they don't clash with the step 2 labels
    rows = rows.rename(columns={"cue": "screen_cue", "rechecked": "screen_rechecked"})
    rows["recommendation"] =rows["voted_up"].map({True: "recommended",
                                                   False: "not recommended"})
    # Fixed shuffle so every request mixes games and sides; the pilot is the first N.
    rows = rows.sample(frac=1, random_state=cfg["sampling"]["seed"]).reset_index(drop=True)
    if args.pilot:
        rows = rows.head(args.pilot)
    meta = {"prompt_version": version, "provider": provider, "model": model, "effort": effort}

    if not args.merge_only:
        recs = rows[["review_id", "recommendation", "review"]].to_dict("records")
        batches = [recs[i:i + batch_size] for i in range(0, len(recs), batch_size)]
        todo = []
        for n, b in enumerate(batches, 1):
            out = label_dir / f"batch_{n:04d}.jsonl"
            m = out.with_suffix(".meta.json")
            if m.exists():
                old = json.loads(m.read_text(encoding="utf-8"))
                if not old["failures"] and old["n_reviews"] == len(b):
                    continue
            todo.append((b, out))
        print(f"{len(batches)} batches of up to {batch_size}; {len(todo)} to run with "
              f"{provider} {model} (effort {effort}), {args.workers} at a time")
        call, api_errors = make_caller(provider, model, effort)
        tot = {"in": 0, "out": 0, "fail": 0, "done": 0}
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(run_batch, call, meta, system, b, out): out for b, out in todo}
            for fut in as_completed(futs):
                try:
                    bm = fut.result()
                except api_errors as e:
                    print(f"{futs[fut].name}: API error, will retry on the next run: {e}")
                    continue
                tot["in"] += bm["input_tokens"]
                tot["out"] += bm["output_tokens"]
                tot["fail"] += len(bm["failures"])
                tot["done"] += 1
                if tot["done"] % 20 == 0 or tot["done"] == len(todo):
                    print(f"  {tot['done']}/{len(todo)} batches, tokens in/out "
                          f"{tot['in']:,}/{tot['out']:,}, unlabeled {tot['fail']}")
        recheck(call, system, rows, label_dir, args.workers)
    merge(cfg, rows, label_dir, bool(args.pilot), meta)


if __name__ == "__main__":
    main()
