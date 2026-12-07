"""Step 1 labeling: screen every sampled review for story / narrative / value content.

An LLM reads each review's ID and text only (no game, recommendation, playtime or votes) and
answers story_related true/false with a short supporting quote.

Prompt versions (prompts/<version>.txt, choose with --prompt):
  story_screen_v1  very inclusive: any mention of story, characters, emotion or values
  story_screen_v2  (default) stricter: the reviewer must judge or react to the narrative itself;
                   incidental mentions, memes, name-drops and nostalgia no longer count

    python scripts/screen_with_api.py --pilot 200     # first N reviews only, to check the prompt
    python scripts/screen_with_api.py                 # all of data/processed/sample.csv
    python scripts/screen_with_api.py --merge-only    # rebuild the outputs from saved labels
    python scripts/screen_with_api.py --provider anthropic --model claude-haiku-5-5

Providers (default from labeling.provider / labeling.model in the config):
  openai     needs OPENAI_API_KEY set in your own terminal (default model gpt-6-luna)
  anthropic  needs `ant auth login` or ANTHROPIC_API_KEY (default model claude-haiku-5-5)
Resumable: each request's labels are saved as they finish; reruns skip finished batches.
Cue check: after the batches, every story_related review whose cue is not found in its own text
(a sign the label was mixed up with another review in the same request) is labeled again on its
own, with the same prompt; that answer replaces the batch answer (saved in recheck.jsonl).
Output: data/labels/<prompt version>/<model>/batch_XXXX.jsonl (+ .meta.json per batch)
        data/labels/<prompt version>/<model>/recheck.jsonl  single-review re-labels
        data/processed/sample_screened.csv    every sampled review + story_related + cue
        data/processed/story_reviews.csv      only story_related == true (input to step 2)
        results/screen_summary.csv / .json    counts by game and recommendation
        (a --pilot run writes *_pilot_<v1|v2>.* instead, so pilots of different prompts coexist)
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402

PROMPT_VERSION = "story_screen_v2"  # default; overridden by --prompt
DEFAULT_MODELS = {"openai": "gpt-6-luna", "anthropic": "claude-haiku-5-5"}
SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "review_id": {"type": "string"},
                    "story_related": {"type": "boolean"},
                    "cue": {"type": "string"},
                },
                "required": ["review_id", "story_related", "cue"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}


# ---- provider calls: each returns (reply_text, info) or raises ValueError ------------------

def call_anthropic(client, model: str, effort: str, system: str, user: str,
                   schema: dict = SCHEMA, name: str = "story_screen") -> tuple[str, dict]:
    msg = client.messages.create(
        model=model, max_tokens=16000, system=system,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": user}])
    info = {"model": msg.model, "stop_reason": msg.stop_reason,
            "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}
    if msg.stop_reason in ("refusal", "max_tokens"):
        raise ValueError(f"stop_reason={msg.stop_reason}")
    return next(b.text for b in msg.content if b.type == "text"), info


def call_openai(client, model: str, effort: str, system: str, user: str,
                schema: dict = SCHEMA, name: str = "story_screen") -> tuple[str, dict]:
    resp = client.responses.create(
        model=model, instructions=system, input=user,
        reasoning={"effort": effort},
        max_output_tokens=25000,  # room for reasoning tokens; an incomplete reply has no output
        text={"format": {"type": "json_schema", "name": name,
                         "schema": schema, "strict": True}})
    info = {"model": resp.model, "stop_reason": resp.status,
            "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.status == "incomplete":
        reason = getattr(resp.incomplete_details, "reason", None)
        raise ValueError(f"incomplete reply ({reason})")
    for item in resp.output:
        for part in getattr(item, "content", None) or []:
            if getattr(part, "type", "") == "refusal":
                raise ValueError(f"refusal: {part.refusal[:80]}")
    if not resp.output_text:
        raise ValueError("empty reply")
    return resp.output_text, info


# ---- labeling ------------------------------------------------------------------------------

def label_once(call, system: str, rows: list[dict]) -> tuple[list, dict]:
    """One request. Returns (labels, info); raises ValueError if the reply can't be used."""
    user = "Screen these reviews:\n" + "\n".join(
        json.dumps({"review_id": r["review_id"], "text": r["review"]}, ensure_ascii=False)
        for r in rows)
    text, info = call(system=system, user=user)
    labels = json.loads(text)["labels"]
    want = [r["review_id"] for r in rows]
    got = [str(x["review_id"]) for x in labels]
    if sorted(got) != sorted(want):
        raise ValueError(f"ids differ: missing {sorted(set(want) - set(got))[:5]}, "
                         f"extra {sorted(set(got) - set(want))[:5]}, {len(got)} for {len(want)}")
    return labels, info


def label_rows(call, system, rows, depth=0) -> tuple[list, list, list]:
    """Label rows; on a bad reply, split in half and retry. Returns (labels, infos, failures)."""
    try:
        labels, info = label_once(call, system, rows)
        return labels, [info], []
    except (ValueError, KeyError) as e:
        if len(rows) == 1:
            if depth < 4:  # a single review: retry a few times before giving up
                return label_rows(call, system, rows, depth + 1)
            return [], [], [{"review_id": rows[0]["review_id"], "error": str(e)}]
        mid = len(rows) // 2
        a = label_rows(call, system, rows[:mid], depth + 1)
        b = label_rows(call, system, rows[mid:], depth + 1)
        return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def run_batch(call, effort, system, rows, out: Path) -> dict:
    t0 = time.time()
    labels, infos, failures = label_rows(call, system, rows)
    with open(out, "w", encoding="utf-8") as f:
        for x in labels:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    meta = {"batch": out.name, "prompt_version": PROMPT_VERSION, "effort": effort,
            "models": sorted({i["model"] for i in infos}), "n_requests": len(infos),
            "n_reviews": len(rows), "n_labeled": len(labels), "failures": failures,
            "input_tokens": sum(i["input_tokens"] for i in infos),
            "output_tokens": sum(i["output_tokens"] for i in infos),
            "seconds": round(time.time() - t0, 1), "utc": datetime.now(timezone.utc).isoformat()}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


# ---- cue check -----------------------------------------------------------------------------

def _norm(s: str) -> str:
    s = re.sub(r"\[/?[a-z0-9*]+(=[^\]]*)?\]", " ", str(s).lower())  # Steam BBCode tags
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def cue_ok(cue: str, text: str) -> bool:
    """True if the cue (allowing '...' gaps and edge punctuation) appears in the review text."""
    t = _norm(text)
    pieces = [p.strip(" .,!?;:\"'()-") for p in re.split(r"\.\.\.|…", _norm(cue))]
    pieces = [p for p in pieces if p]
    return bool(pieces) and all(p in t for p in pieces)


def load_labels(label_dir: Path) -> list[dict]:
    """Batch labels, then single-review re-labels, so a later entry wins for the same review."""
    labels = []
    for p in sorted(label_dir.glob("batch_*.jsonl")) + [label_dir / "recheck.jsonl"]:
        if p.exists():
            with open(p, encoding="utf-8") as f:
                labels += [json.loads(line) for line in f if line.strip()]
    return labels


def recheck(call, system: str, rows: pd.DataFrame, label_dir: Path, workers: int) -> None:
    """Re-label, one review per request, every true label whose cue is not in its own review."""
    out = label_dir / "recheck.jsonl"
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {json.loads(line)["review_id"] for line in f if line.strip()}
    texts = dict(zip(rows["review_id"], rows["review"]))
    batch = {}
    for p in sorted(label_dir.glob("batch_*.jsonl")):
        with open(p, encoding="utf-8") as f:
            batch.update({str(x["review_id"]): x for x in map(json.loads, f) if x})
    bad = [rid for rid, x in batch.items()
           if rid in texts and rid not in done and x["story_related"]
           and not cue_ok(x["cue"], texts[rid])]
    print(f"cue check: {len(bad)} true label(s) with a cue not found in their own review"
          + (", re-labeling each on its own" if bad else ""))
    if not bad:
        return
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(label_rows, call, system,
                            [{"review_id": rid, "review": texts[rid]}]): rid for rid in bad}
        for fut in as_completed(futs):
            rid = futs[fut]
            try:
                labels, infos, failures = fut.result()
            except Exception as e:  # keep the batch answer; retried on the next run
                print(f"  {rid}: recheck failed ({type(e).__name__}), keeping the batch label")
                continue
            if labels:
                x = labels[0]
                results.append({**x, "review_id": rid, "rechecked": True,
                                "batch_story_related": batch[rid]["story_related"],
                                "batch_cue": batch[rid]["cue"],
                                "input_tokens": sum(i["input_tokens"] for i in infos),
                                "output_tokens": sum(i["output_tokens"] for i in infos)})
    with open(out, "a", encoding="utf-8") as f:
        for x in results:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    flipped = sum(1 for x in results if not x["story_related"])
    print(f"  re-labeled {len(results)}: {flipped} now false, {len(results) - flipped} still true")


def make_caller(provider: str, model: str, effort: str):
    """Build the client, check credentials and model with a free call, return call(system, user)."""
    if provider == "openai":
        import openai
        try:
            client = openai.OpenAI(max_retries=6)
            client.models.retrieve(model)
        except (openai.OpenAIError,) as e:
            if isinstance(e, openai.NotFoundError):
                sys.exit(f"Model {model!r} not found for this OpenAI account.")
            sys.exit(f"OpenAI credentials not working ({type(e).__name__}). Set OPENAI_API_KEY in "
                     "your own terminal, then rerun from that terminal.")
        errors = (openai.APIError,)
        fn = call_openai
    else:
        import anthropic
        client = anthropic.Anthropic(max_retries=6)
        try:
            client.models.retrieve(model)
        except (TypeError, anthropic.AuthenticationError) as e:
            sys.exit(f"No working Anthropic credentials ({type(e).__name__}). Run `ant auth login`, "
                     "or set ANTHROPIC_API_KEY in your own terminal, then rerun.")
        except anthropic.NotFoundError:
            sys.exit(f"Model {model!r} not found for this account.")
        errors = (anthropic.APIError,)
        fn = call_anthropic
    return functools.partial(fn, client, model, effort), errors


# ---- merge ---------------------------------------------------------------------------------

def merge(cfg: dict, sample: pd.DataFrame, label_dir: Path, limit: int | None,
          provider: str, model: str) -> None:
    lab = pd.DataFrame(load_labels(label_dir),
                       columns=["review_id", "story_related", "cue", "rechecked"])
    lab["review_id"] = lab["review_id"].astype(str)
    lab["rechecked"] = lab["rechecked"].fillna(False).astype(bool)
    lab = lab.drop_duplicates("review_id", keep="last")
    scope = sample.head(limit) if limit else sample
    merged = scope.merge(lab, on="review_id", how="left")
    merged["recommendation"] = merged["voted_up"].map({True: "positive", False: "negative"})
    merged["rechecked"] = merged["rechecked"].fillna(False).astype(bool)

    proc =project_path(cfg["paths"]["processed_dir"])
    res = project_path(cfg["paths"]["results_dir"])
    res.mkdir(parents=True, exist_ok=True)
    suffix = f"_pilot_{PROMPT_VERSION.rsplit('_', 1)[-1]}" if limit else ""
    merged.to_csv(proc / f"sample_screened{suffix}.csv", index=False)
    kept = merged[merged["story_related"] == True]  # noqa: E712
    kept.to_csv(proc / f"story_reviews{suffix}.csv", index=False)

    tab = (merged.assign(story=merged["story_related"].map({True: "yes", False: "no"})
                         .fillna("unlabeled"))
           .pivot_table(index="game", columns=["recommendation", "story"], values="review_id",
                        aggfunc="count", fill_value=0))
    tab.to_csv(res / f"screen_summary{suffix}.csv")
    n_labeled = int(merged["story_related"].notna().sum())
    summary = {
        "prompt_version": PROMPT_VERSION, "provider": provider, "model": model,
        "n_reviews": int(len(merged)), "n_labeled": n_labeled,
        "n_story_related": int(len(kept)),
        "share_story_related": round(len(kept) / max(1, n_labeled), 4),
        "n_rechecked": int(merged["rechecked"].sum()),
        "by_recommendation": {rec: {"story": int((g["story_related"] == True).sum()),  # noqa: E712
                                    "total": int(len(g))}
                              for rec, g in merged.groupby("recommendation")},
        "by_game": {game: {rec: {"story": int(((g["recommendation"] == rec)
                                               & (g["story_related"] == True)).sum()),  # noqa: E712
                                 "total": int((g["recommendation"] == rec).sum())}
                           for rec in ("positive", "negative")}
                    for game, g in merged.groupby("game", sort=False)},
    }
    (res / f"screen_summary{suffix}.json").write_text(json.dumps(summary, indent=2),
                                                      encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "by_game"}, indent=2))
    print("\nStory-related per game (positive story/total | negative story/total):")
    for game, v in summary["by_game"].items():
        p, n = v["positive"], v["negative"]
        print(f"  {game:38s} {p['story']:5d}/{p['total']:<5d} | {n['story']:5d}/{n['total']:<5d}")


def main() -> None:
    global PROMPT_VERSION
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--provider", choices=["openai", "anthropic"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--prompt", default=PROMPT_VERSION,
                    help="prompt version, a file in prompts/ (default %(default)s)")
    ap.add_argument("--effort", default="low",
                    help="reasoning effort, e.g. none/low/medium (valid values depend on the model)")
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--pilot", type=int, help="only the first N reviews (in shuffled order)")
    ap.add_argument("--merge-only", action="store_true")
    args = ap.parse_args()
    PROMPT_VERSION = args.prompt

    cfg = load_config(args.config)
    lcfg = cfg["labeling"]
    provider = args.provider or lcfg.get("provider", "anthropic")
    model = args.model or (lcfg["model"] if lcfg.get("provider", "anthropic") == provider
                           else DEFAULT_MODELS[provider])
    system = project_path(f"prompts/{PROMPT_VERSION}.txt").read_text(encoding="utf-8")
    if not system.startswith(f"PROMPT VERSION: {PROMPT_VERSION}\n"):
        sys.exit(f"prompts/{PROMPT_VERSION}.txt does not start with its version header")
    label_dir = project_path(cfg["paths"]["labels_dir"]) / PROMPT_VERSION / model
    label_dir.mkdir(parents=True, exist_ok=True)

    sample = pd.read_csv(project_path(cfg["paths"]["processed_dir"]) / "sample.csv",
                         dtype={"review_id": str})
    # Fixed shuffle so every request mixes games and recommendations.
    sample = sample.sample(frac=1, random_state=cfg["sampling"]["seed"]).reset_index(drop=True)

    if not args.merge_only:
        rows = sample.head(args.pilot) if args.pilot else sample
        records = rows[["review_id", "review"]].to_dict("records")
        batches = [records[i:i + args.batch_size] for i in range(0, len(records), args.batch_size)]
        todo = []
        for n, b in enumerate(batches, 1):
            out = label_dir / f"batch_{n:04d}.jsonl"
            meta = out.with_suffix(".meta.json")
            if meta.exists() and not json.loads(meta.read_text(encoding="utf-8"))["failures"]:
                continue  # finished earlier
            todo.append((b, out))
        print(f"{len(batches)} batches of up to {args.batch_size}; {len(todo)} to run with "
              f"{provider} {model} (effort {args.effort}), {args.workers} at a time")
        call, api_errors = make_caller(provider, model, args.effort)
        totals = {"in": 0, "out": 0, "fail": 0, "done": 0}
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_batch, call, args.effort, system, b, out): out
                       for b, out in todo}
            for fut in as_completed(futures):
                try:
                    meta = fut.result()
                except api_errors as e:
                    print(f"{futures[fut].name}: API error, will retry on the next run: {e}")
                    continue
                totals["in"] += meta["input_tokens"]
                totals["out"] += meta["output_tokens"]
                totals["fail"] += len(meta["failures"])
                totals["done"] += 1
                if totals["done"] % 20 == 0 or totals["done"] == len(todo):
                    print(f"  {totals['done']}/{len(todo)} batches, tokens in/out "
                          f"{totals['in']:,}/{totals['out']:,}, unlabeled {totals['fail']}")
        recheck(call, system, rows, label_dir, args.workers)
    merge(cfg, sample, label_dir, args.pilot, provider, model)


if __name__ == "__main__":
    main()
