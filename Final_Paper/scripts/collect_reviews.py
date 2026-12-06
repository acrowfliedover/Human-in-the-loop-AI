"""Collect English Steam reviews, separately for positive and negative.

Run from the Final_Paper folder:
    python scripts/collect_reviews.py                          # the config's `game`
    python scripts/collect_reviews.py --all-games              # every game in `games`
    python scripts/collect_reviews.py --games "Far Cry 5" far_cry_5 377160   # by name, slug or appid
    python scripts/collect_reviews.py --max-per-type 3000      # cap pool size
    python scripts/collect_reviews.py --review-types negative   # one type only

Resumable: progress is checkpointed after every page. Re-running continues
where it stopped and never writes the same review twice.
Output: data/raw/<game>_<type>.jsonl (one review per line, no Steam IDs)
        data/raw/<game>_<type>_state.json (cursor, counts, query summary)
        data/raw/collect_<game>.log
where <game> is the configured name in file form, e.g. far_cry_5.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, pick_games, project_path, raw_file, slug  # noqa: E402
from src.steam_client import REVIEWS_URL, SteamClient, SteamEndpointError, strip_review  # noqa: E402

log = logging.getLogger("collect")


def collect_type(client: SteamClient, cfg: dict, game: dict, review_type: str,
                 max_reviews: int | None) -> int:
    ccfg, appid = cfg["collection"], game["appid"]
    out_path = raw_file(cfg, game["name"], review_type)
    state_path = raw_file(cfg, game["name"], review_type, "_state.json")

    seen = load_saved_ids(out_path)
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    if state.get("finished"):
        log.info("%s: already finished (%d reviews). Delete %s to recollect.",
                 review_type, len(seen), state_path.name)
        return len(seen)
    cursor = state.get("next_cursor", "*")
    if cursor != "*" and len(seen) < state.get("n_saved", 0):
        # The last run stopped while writing: the cursor is past reviews that never
        # reached the file. Walk the list again from the start; saved IDs are skipped.
        log.warning("%s: file has %d reviews but %d were recorded; re-walking from the start "
                    "so none are missed", review_type, len(seen), state["n_saved"])
        cursor = "*"
    elif cursor != "*":
        log.info("%s: resuming with %d reviews already saved", review_type, len(seen))

    state.setdefault("started_utc", datetime.now(timezone.utc).isoformat())
    state["api"] = REVIEWS_URL
    state["game"], state["appid"] = game["name"], appid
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
            state["n_strays"] = state.get("n_strays", 0) + data.get("n_strays", 0)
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


def load_saved_ids(out_path: Path) -> set[str]:
    """Read saved review IDs, first cutting off a half-written last line if there is one."""
    seen: set[str] = set()
    if not out_path.exists():
        return seen
    raw = out_path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        keep = raw.rfind(b"\n") + 1
        log.warning("%s: removing a half-written last line (%d bytes)",
                    out_path.name, len(raw) - keep)
        with open(out_path, "r+b") as f:
            f.truncate(keep)
    with open(out_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                seen.add(json.loads(line)["review_id"])
    return seen


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--appid", type=int, help="one game by appid (same as --games <appid>)")
    ap.add_argument("--games", nargs="+", help="games from the config list, by name, slug or appid")
    ap.add_argument("--all-games", action="store_true", help="every game in the config list")
    ap.add_argument("--max-per-type", type=int)
    ap.add_argument("--review-types", nargs="+", choices=["positive", "negative"])
    ap.add_argument("--delay", type=float)
    args = ap.parse_args()

    cfg = load_config(args.config)
    ccfg = cfg["collection"]
    wanted = list(args.games or []) + ([str(args.appid)] if args.appid else [])
    games = pick_games(cfg, wanted, all_games=args.all_games)
    types = args.review_types or ccfg["review_types"]
    max_reviews = args.max_per_type if args.max_per_type is not None else ccfg["max_per_type"]
    raw_dir = project_path(cfg["paths"]["raw_dir"])
    raw_dir.mkdir(parents=True, exist_ok=True)

    # The Windows console may not be UTF-8; never crash on a store name like "Far Cry® 5".
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(errors="backslashreplace")
    console = logging.StreamHandler()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[console])
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    client = SteamClient(delay_seconds=args.delay or ccfg["delay_seconds"],
                         max_retries=ccfg["max_retries"], timeout_seconds=ccfg["timeout_seconds"])

    failed = []
    for game in games:
        fh = logging.FileHandler(raw_dir / f"collect_{slug(game['name'])}.log", encoding="utf-8")
        fh.setFormatter(fmt)
        logging.getLogger().addHandler(fh)
        try:
            name = client.app_name(game["appid"])
            log.info("App %s = %r (config says %r)", game["appid"], name, game["name"])
            if name and norm(game["name"]) not in norm(name):
                log.error("Store name does not match the configured game name. "
                          "Check the appid; skipping %s.", game["name"])
                failed.append(game["name"])
                continue
            for t in types:
                collect_type(client, cfg, game, t, max_reviews)
        except (SteamEndpointError, OSError, ValueError) as e:
            # OSError covers network failures after all retries (requests errors subclass it).
            log.error("%s: %s", game["name"], e)
            log.error("Progress so far is kept; rerun once this is fixed.")
            failed.append(game["name"])
        finally:
            logging.getLogger().removeHandler(fh)
            fh.close()
    if failed:
        log.error("Not finished: %s", ", ".join(failed))
        sys.exit(1)


def norm(name: str) -> str:
    """Compare names ignoring case, punctuation and trademark signs."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


if __name__ == "__main__":
    main()
