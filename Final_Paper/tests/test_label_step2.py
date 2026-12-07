import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import label_step2 as ls  # noqa: E402

GOOD = {"review_id": "1", "story_weight": 7, "story_reason": "agency", "reason_other": "",
        "evidence": "my choices did not matter", "weight_confidence": 8, "reason_confidence": 6}


def test_check_label_accepts_scores_and_opposed():
    assert ls.check_label(GOOD) is None
    assert ls.check_label({**GOOD, "story_weight": -1}) is None
    assert ls.check_label({**GOOD, "story_weight": 10, "weight_confidence": 1}) is None
    assert ls.check_label({**GOOD, "story_reason": "general"}) is None  # added in v2


def test_check_label_rejects_out_of_range():
    for bad in ({"story_weight": 0}, {"story_weight": 11}, {"story_weight": 5.5},
                {"story_weight": True}, {"story_reason": "plot"}, {"weight_confidence": 0},
                {"reason_confidence": 11}, {"reason_confidence": True}, {"evidence": ""},
                {"evidence": " ".join(["word"] * 30)}):
        assert ls.check_label({**GOOD, **bad}) is not None, bad


def test_reason_other_only_with_other():
    assert ls.check_label({**GOOD, "story_reason": "other",
                           "reason_other": "story too similar to another game"}) is None
    assert ls.check_label({**GOOD, "story_reason": "other", "reason_other": ""}) is not None
    assert ls.check_label({**GOOD, "story_reason": "other",
                           "reason_other": " ".join(["w"] * 9)}) is not None
    assert ls.check_label({**GOOD, "reason_other": "something"}) is not None
    assert ls.check_label({k: v for k, v in GOOD.items() if k != "reason_other"}) is not None
    assert "reason_other" in ls.SCHEMA["properties"]["labels"]["items"]["required"]


def _fake(bad_ids=()):
    """A stand-in model: valid labels, except an out-of-range weight for bad_ids in a group."""
    calls = []

    def call(system, user, schema, name):
        rows = [json.loads(line) for line in user.splitlines()[1:]]
        calls.append(len(rows))
        assert all(set(r) == {"review_id", "recommendation", "text"} for r in rows)
        out = [{**GOOD, "review_id": r["review_id"],
                "story_weight": 99 if (r["review_id"] in bad_ids and len(rows) > 1) else 3}
               for r in rows]
        return json.dumps({"labels": out}), {"model": "fake", "input_tokens": 1,
                                             "output_tokens": 1}
    return call, calls


def test_label_rows_splits_on_invalid_value():
    rows = [{"review_id": str(i), "recommendation": "recommended", "review": "x"}
            for i in range(8)]
    call, calls = _fake(bad_ids={"5"})
    labels, infos, failures = ls.label_rows(call, "sys", rows)
    assert sorted(x["review_id"] for x in labels) == [str(i) for i in range(8)]
    assert not failures and calls[0] == 8 and 1 in calls
