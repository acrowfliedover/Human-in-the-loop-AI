"""Offline tests for the Steam client (no network) and label validation."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.labels import validate  # noqa: E402
from src.steam_client import SteamClient, SteamEndpointError, strip_review  # noqa: E402


class FakeResp:
    def __init__(self, data, status_code=200, headers=None):
        self.status_code, self._data = status_code, data
        self.headers = headers or {"Content-Type": "application/json"}
        self.text = json.dumps(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        pass


def neg(rid, **kw):
    return {"recommendationid": rid, "voted_up": False, "language": "english", **kw}


class FakeSession:
    """Serves three pages, then an empty page; records the arguments requested."""
    def __init__(self):
        self.headers, self.inputs = {}, []
        self.pages = {
            "*": {"cursor": "c1", "query_summary": {"num_reviews": 1},
                  "reviews": [neg("1", author={"steamid": "X", "playtime_at_review": 5})]},
            "c1": {"cursor": "c2", "reviews": [neg("2")]},
            "c2": {"cursor": "c3", "reviews": [neg("3")]},
            "c3": {"cursor": "c3", "reviews": []},
        }

    @property
    def cursors(self):
        return [i["cursor"] for i in self.inputs]

    def get(self, url, params, timeout, allow_redirects=True):
        inp = json.loads(params["input_json"])
        self.inputs.append(inp)
        return FakeResp({"response": self.pages[inp["cursor"]]})


def test_pagination_stops_and_drops_steamid():
    s = FakeSession()
    c = SteamClient(delay_seconds=0, session=s)
    pages = list(c.iter_pages(1222140, review_type="negative"))
    assert s.cursors == ["*", "c1", "c2", "c3"]
    ids = [r["recommendationid"] for p, _ in pages for r in p["reviews"]]
    assert ids == ["1", "2", "3"]
    row = strip_review(pages[0][0]["reviews"][0], 1222140)
    assert "steamid" not in str(row) and row["review_id"] == "1"
    assert row["author_playtime_at_review"] == 5


def test_filters_sent_as_numbers():
    s = FakeSession()
    list(SteamClient(delay_seconds=0, session=s).iter_pages(
        1222140, review_type="negative", filter="recent", purchase_type="all"))
    inp = s.inputs[0]
    assert inp["review_type"] == 2 and inp["filter"] == 1 and inp["purchase_type"] == 1
    assert inp["languages"] == ["english"] and inp["appid"] == 1222140


def test_unknown_filter_word_rejected():
    with pytest.raises(ValueError):
        list(SteamClient(delay_seconds=0, session=FakeSession()).iter_pages(
            1, review_type="bad"))


def test_repeated_cursor_stops():
    s = FakeSession()
    s.pages["c1"]["cursor"] = "*"  # loops back
    c = SteamClient(delay_seconds=0, session=s)
    assert len(list(c.iter_pages(1, review_type="negative"))) == 2


def test_ignored_filter_is_caught():
    s = FakeSession()
    s.pages["c1"]["reviews"] = [neg(str(i)) for i in range(10, 30)] + [
        {"recommendationid": str(i), "voted_up": True, "language": "english"}
        for i in range(30, 40)]  # a third of the page is positive
    with pytest.raises(SteamEndpointError, match="don't match"):
        list(SteamClient(delay_seconds=0, session=s).iter_pages(1, review_type="negative"))


def test_wrong_language_is_caught():
    s = FakeSession()
    s.pages["c2"]["reviews"] = [neg(str(i), language="schinese") for i in range(10, 20)]
    with pytest.raises(SteamEndpointError, match="schinese"):
        list(SteamClient(delay_seconds=0, session=s).iter_pages(1, review_type="negative"))


def test_single_stray_is_kept_and_counted():
    s = FakeSession()
    s.pages["c1"]["reviews"] = [neg(str(i)) for i in range(10, 40)] + [
        {"recommendationid": "99", "voted_up": True, "language": "english"}]
    pages = list(SteamClient(delay_seconds=0, session=s).iter_pages(1, review_type="negative"))
    assert sum(p["n_strays"] for p, _ in pages) == 1
    assert "99" in [r["recommendationid"] for p, _ in pages for r in p["reviews"]]


def test_redirect_fails_fast_without_retrying():
    class RedirectSession(FakeSession):
        def get(self, url, params, timeout, allow_redirects=True):
            self.inputs.append({"cursor": "*"})
            return FakeResp({}, status_code=302,
                            headers={"Location": "https://store.steampowered.com/"})

    s = RedirectSession()
    with pytest.raises(SteamEndpointError, match="redirected"):
        list(SteamClient(delay_seconds=0, session=s).iter_pages(1, review_type="negative"))
    assert len(s.inputs) == 1


def test_label_validation():
    good = {"review_id": "1", "story_related": "yes", "story_role": "primary",
            "story_valence": "praise", "confidence": 0.9, "evidence": "great story"}
    assert validate(good) == []
    assert validate({**good, "story_related": "no"})  # role must be none
    assert validate({**good, "confidence": 1.5})
    assert validate({**good, "story_related": "ambiguous"})  # cannot be primary
