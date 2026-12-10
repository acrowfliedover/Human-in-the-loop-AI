import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_validation_forms import build_gs, clean_text, draw_sample, looks_english  # noqa: E402

HV = {"forms": ["A", "B", "C"], "confidence": "min", "low_max": 6, "high_min": 8,
      "attention_checks": 2, "seed": 1, "completion_code": "C0DE"}


def fake_labels(n_per_cell=5):
    rows, i = [], 0
    for game in ["G1", "G2"]:
        for rec in ["recommended", "not recommended"]:
            for wc, rc in [(5, 9), (6, 6), (7, 7), (9, 8), (8, 10)] * n_per_cell:
                rows.append({"review_id": str(i), "game": game, "recommendation": rec,
                             "weight_confidence": wc, "reason_confidence": rc,
                             "review": "The story is great and the characters are well written.",
                             "story_weight": 5, "story_reason": "craft"})
                i += 1
    return pd.DataFrame(rows)


def test_one_review_per_form_per_cell():
    s = draw_sample(fake_labels(), HV)
    assert len(s) == 2 * 2 * 2 * 3
    assert s.review_id.is_unique
    assert (s.groupby(["form", "game", "recommendation", "conf_group"]).size() == 1).all()
    # min-confidence rule: (5, 9) and (6, 6) are low, (9, 8) and (8, 10) high, (7, 7) neither
    low = s[s.conf_group == "low"]
    assert (low[["weight_confidence", "reason_confidence"]].min(axis=1) <= 6).all()
    assert (s[["weight_confidence", "reason_confidence"]].min(axis=1) != 7).all()
    assert list(s[s.form == "A"].position) == list(range(1, 9))


def test_games_filter():
    s = draw_sample(fake_labels(), {**HV, "games": ["G2"]})
    assert set(s.game) == {"G2"} and len(s) == 2 * 2 * 3


def test_sample_is_reproducible():
    a, b = draw_sample(fake_labels(), HV), draw_sample(fake_labels(), HV)
    assert list(a.review_id) == list(b.review_id)


def test_clean_text_and_language():
    assert clean_text("[h1]Story[/h1]\r\n[list][*]good[*]bad[/list]") == "Story\n\n• good\n• bad"
    assert looks_english("The story was boring and I did not care about the characters at all.")
    assert not looks_english("La historia es muy buena pero el juego tiene muchos errores.")


def test_gs_has_every_review_and_code():
    s = draw_sample(fake_labels(), HV)
    gs = build_gs(s, HV, minutes=20)
    assert '"C0DE"' in gs and "function buildForm_A()" in gs
    assert all(f'"code": "{c}"' in gs for c in s.code)
    assert "const ASK_EVIDENCE = false;" in gs          # off by default
    assert "const ASK_EVIDENCE = true;" in build_gs(s, {**HV, "ask_evidence": True}, minutes=20)
