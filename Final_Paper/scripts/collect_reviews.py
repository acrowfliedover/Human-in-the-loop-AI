"""Collect English Steam reviews for one game, separately for positive and negative.

Run from the Final_Paper folder:
    python scripts/collect_reviews.py
    python scripts/collect_reviews.py --max-per-type 3000      # cap pool size
    python scripts/collect_reviews.py --review-types negative   # one type only

Resumable: progress is checkpointed after every page. Re-running continues
where it stopped and never writes the same review twice.
Output: data/raw/<appid>_<type>.jsonl (one review per line, no Steam IDs)
        data/raw/<appid>_<type>_state.json (cursor, counts, query summary)
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402
from src.steam_client import REVIEWS_URL, SteamClient, SteamEndpointError, strip_review  # noqa: E402

log = logging.getLogger("collect")


def collect_type(client: SteamClient, appid: int, review_type: str, ccfg: dict,
                 raw_dir: Path, max_reviews: int | None) -> int:
    out_path = raw_dir / f"{appid}_{review_type}.jsonl"
    state_path = raw_dir / f"{appid}_{review_type}_state.json"

    seen: set[str] = set()
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                seen.add(json.loads(line)["review_id"])
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    if state.get("finished"):
        log.info("%s: already finished (%d reviews). Delete %s to recollect.",
                 review_type, len(seen), state_path.name)
        return len(seen)
    cursor = state.get("next_cursor", "*")
    if cursor != "*":
        log.info("%s: resuming with %d reviews already saved", review_type, len(seen))

    state.setdefault("started_utc", datetime.now(timezone.utc).isoformat())
    state["api"] = REVIEWS_URL
    state["params"] = {k: ccfg[k] for k in
                       ("language", "filter", "purchase_type", "filter_offtopic_activity")}
    finished = True
    with open(out_path, "a", encoding="utf-8") as out:
        for page_no, (data, used_cursor) in enumerate(client.iter_pages(
                appid, review_type=review_type, language=ccfg["language"],
                filter=ccfg["filter"], purchase_type=ccfg["purchase_type"],
                filter_offtopic_activity=ccfg["filter_offtopic_activity"],
                num_per_page=ccfg["num_per_page"], cursor=cursor), start=1):
            if used_cursor == "*" and "query_summary" in data:
                state["query_summary"] = data["query_summary"]
                log.info("%s: Steam reports %s", review_type, data["query_summary"])
            new = 0
            for r in data.get("reviews", []):
                row = strip_review(r, appid)
                if row["review_id"] in seen:
                    continue
                seen.add(row["review_id"])
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                new += 1
                if max_reviews and len(seen) >= max_reviews:
                    break
            out.flush()
            state["next_cursor"] = data.get("cursor") or used_cursor
            state["n_saved"] = len(seen)
            state["updated_utc"] = datetime.now(timezone.utc).isoformat()
            state_path.write_text(json.dumps(state, indent=2))
            if page_no % 10 == 0 or new == 0:
                log.info("%s: page %d, +%d new, %d total", review_type, page_no, new, len(seen))
            if max_reviews and len(seen) >= max_reviews:
                finished = False  # capped, not exhausted
                break
    state["finished"] = finished
    state["capped_at"] = max_reviews if not finished else None
    state_path.write_text(json.dumps(state, indent=2))
    log.info("%s: done, %d reviews saved to %s", review_type, len(seen), out_path)
    return len(seen)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--appid", type=int)
    ap.add_argument("--max-per-type", type=int)
    ap.add_argument("--review-types", nargs="+", choices=["positive", "negative"])
    ap.add_argument("--delay", type=float)
    args = ap.parse_args()

    cfg = load_config(args.config)
    ccfg = cfg["collection"]
    appid = args.appid or cfg["game"]["appid"]
    types = args.review_types or ccfg["review_types"]
    max_reviews = args.max_per_type if args.max_per_type is not None else ccfg["max_per_type"]
    raw_dir = project_path(cfg["paths"]["raw_dir"])
    raw_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(raw_dir / "collect.log", encoding="utf-8")])

    client = SteamClient(delay_seconds=args.delay or ccfg["delay_seconds"],
                         max_retries=ccfg["max_retries"], timeout_seconds=ccfg["timeout_seconds"])
    name = client.app_name(appid)
    log.info("App %s = %r (config says %r)", appid, name, cfg["game"]["name"])
    if name and cfg["game"]["name"].lower() not in name.lower():
        log.warning("Store name does not match the configured game name. Check the appid.")

    try:
        for t in types:
            collect_type(client, appid, t, ccfg, raw_dir, max_reviews)
    except SteamEndpointError as e:
        log.error("%s", e)
        log.error("Nothing more was saved. Progress so far is kept; rerun once this is fixed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
