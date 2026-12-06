"""Minimal client for Steam's public review API.

Endpoint: https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/
Arguments go in one `input_json` query parameter. No API key is needed.
Pages with a cursor (start "*"); each response returns the next cursor, and the
last page repeats the cursor it was given with no reviews.

Valve retired the old store endpoint (store.steampowered.com/appreviews/<appid>?json=1)
in late October 2026; it now redirects to the store homepage.

The new API takes numbers, not words, for its filters, and silently ignores
values it does not understand (e.g. review_type="negative" returns a mix).
So this client maps the config's words to the numbers below, and checks every
page's reviews against the filters requested. A few strays are normal (a review
written as positive and later edited to negative can stay in Steam's positive
list for a while); they are kept, counted and logged. If more than
MAX_STRAY_SHARE of a page is wrong, the filter was ignored and it stops.
Values checked by hand on 2026-12-06 against app 1222140:
  review_type:   1 positive, 2 negative (0 = all)
  filter:        1 newest first by creation date, 2 by last update (0 = default order)
  purchase_type: 0 Steam purchases only (default), 1 all, 2 non-Steam only
  languages:     list of Steam language names, e.g. ["english"]

Author Steam IDs are dropped before anything is saved.
"""
from __future__ import annotations

import json
import logging
import random
import time
from typing import Any, Iterator

import requests

log = logging.getLogger(__name__)

REVIEWS_URL = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
APPDETAILS_URL = "https://store.steampowered.com/api/appdetails"
HEADERS = {"User-Agent": "academic-research-steam-reviews/1.0 (course project)"}

MAX_STRAY_SHARE = 0.10  # above this share of mismatched reviews on a page, stop

REVIEW_TYPE = {"all": 0, "positive": 1, "negative": 2}
FILTER = {"all": 0, "recent": 1, "updated": 2}
PURCHASE_TYPE = {"steam": 0, "all": 1, "non_steam": 2}

# Author fields worth keeping for analysis; steamid is deliberately excluded.
AUTHOR_KEEP = [
    "num_games_owned",
    "num_reviews",
    "playtime_forever",
    "playtime_last_two_weeks",
    "playtime_at_review",
    "last_played",
]


class SteamEndpointError(RuntimeError):
    """Steam answered, but not with the data asked for (retrying won't help)."""


def _code(table: dict[str, int], name: str, value: str | int) -> int:
    if isinstance(value, int):
        return value
    try:
        return table[value]
    except KeyError:
        raise ValueError(f"Unknown {name} {value!r}; use one of {sorted(table)}") from None


class SteamClient:
    def __init__(self, delay_seconds: float = 1.0, max_retries: int = 6,
                 timeout_seconds: float = 30, session: requests.Session | None = None):
        self.delay = delay_seconds
        self.max_retries = max_retries
        self.timeout = timeout_seconds
        self.session = session or requests.Session()
        self.session.headers.update(HEADERS)
        self._last_request = 0.0

    def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(self.max_retries + 1):
            wait = self.delay - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                r = self.session.get(url, params=params, timeout=self.timeout,
                                     allow_redirects=False)
                if 300 <= r.status_code < 400:
                    raise SteamEndpointError(
                        f"Steam redirected {url} to {r.headers.get('Location')!r} "
                        "instead of returning data. The endpoint may have been retired.")
                if r.status_code == 200:
                    try:
                        return r.json()
                    except ValueError:
                        raise ValueError(
                            f"Steam returned non-JSON ({r.headers.get('Content-Type')}): "
                            f"{r.text[:120]!r}") from None
                if r.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
            except SteamEndpointError:
                raise
            except (requests.RequestException, ValueError) as e:
                if attempt == self.max_retries:
                    raise
                backoff = min(60, 2 ** attempt) + random.uniform(0, 1)
                log.warning("Request failed (%s); retry %d in %.1fs", e, attempt + 1, backoff)
                time.sleep(backoff)
        raise RuntimeError("unreachable")

    def app_name(self, appid: int) -> str | None:
        data = self._get(APPDETAILS_URL, {"appids": appid, "filters": "basic"})
        entry = data.get(str(appid), {})
        return entry.get("data", {}).get("name") if entry.get("success") else None

    def iter_pages(self, appid: int, *, review_type: str, language: str = "english",
                   filter: str = "recent", purchase_type: str = "all",
                   filter_offtopic_activity: int = 0, num_per_page: int = 100,
                   cursor: str = "*") -> Iterator[tuple[dict[str, Any], str]]:
        """Yield (response, cursor_used) until Steam returns no more reviews.

        `response` has the same shape as the old endpoint's JSON:
        {"reviews": [...], "cursor": "...", "query_summary": {...}}.
        """
        rt = _code(REVIEW_TYPE, "review_type", review_type)
        want_up = {1: True, 2: False}.get(rt)
        base = {
            "appid": appid,
            "languages": [language],
            "review_type": rt,
            "filter": _code(FILTER, "filter", filter),
            "purchase_type": _code(PURCHASE_TYPE, "purchase_type", purchase_type),
            # Sent for parity with the old endpoint; its effect could not be verified.
            "filter_offtopic_activity": filter_offtopic_activity,
            "num_per_page": num_per_page,
        }
        seen_cursors: set[str] = set()
        while True:
            data = self._get(REVIEWS_URL, {"input_json": json.dumps({**base, "cursor": cursor})})
            resp = data.get("response")
            if not isinstance(resp, dict):
                raise SteamEndpointError(f"Unexpected reply from Steam: {str(data)[:200]}")
            reviews = resp.get("reviews") or []
            strays = [r for r in reviews
                      if (want_up is not None and r.get("voted_up") is not want_up)
                      or r.get("language") not in (None, language)]
            if strays:
                ids = [(r.get("recommendationid"), r.get("voted_up"), r.get("language"))
                       for r in strays]
                if len(strays) > max(2, MAX_STRAY_SHARE * len(reviews)):
                    raise SteamEndpointError(
                        f"Asked for {review_type} {language} reviews but {len(strays)} of "
                        f"{len(reviews)} on this page don't match, e.g. {ids[:3]}. "
                        "Steam may have ignored the filter.")
                log.warning("%d review(s) on this page don't match the %s/%s filter; kept "
                            "(likely edited after posting): %s", len(strays), review_type,
                            language, ids)
            resp["reviews"] = reviews
            resp["n_strays"] = len(strays)
            yield resp, cursor
            nxt = resp.get("cursor")
            if not reviews or not nxt or nxt == cursor or nxt in seen_cursors:
                return
            seen_cursors.add(cursor)
            cursor = nxt


def strip_review(r: dict[str, Any], appid: int) -> dict[str, Any]:
    """Flatten one review and drop personal identifiers."""
    author = r.get("author", {}) or {}
    out = {
        "appid": appid,
        "review_id": str(r.get("recommendationid")),
        "language": r.get("language"),
        "review": r.get("review", ""),
        "timestamp_created": r.get("timestamp_created"),
        "timestamp_updated": r.get("timestamp_updated"),
        "voted_up": r.get("voted_up"),
        "votes_up": r.get("votes_up"),
        "votes_funny": r.get("votes_funny"),
        "weighted_vote_score": r.get("weighted_vote_score"),
        "comment_count": r.get("comment_count"),
        "steam_purchase": r.get("steam_purchase"),
        "received_for_free": r.get("received_for_free"),
        "written_during_early_access": r.get("written_during_early_access"),
        "primarily_steam_deck": r.get("primarily_steam_deck"),
        "refunded": r.get("refunded"),
    }
    for k in AUTHOR_KEEP:
        out[f"author_{k}"] = author.get(k)
    return out
