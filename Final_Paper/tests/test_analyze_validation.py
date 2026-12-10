import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze_validation import kripp_alpha, majority  # noqa: E402

# Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", example C:
# 4 coders x 12 units with missing values; published alpha: nominal 0.743, interval 0.849.
CODERS = [
    [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
    [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
    [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
    [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
]
UNITS = [list(u) for u in zip(*CODERS)]


def test_alpha_matches_published_example():
    assert kripp_alpha(UNITS, "nominal") == pytest.approx(0.743, abs=0.001)
    assert kripp_alpha(UNITS, "interval") == pytest.approx(0.849, abs=0.001)


def test_alpha_perfect_agreement():
    assert kripp_alpha([[1, 1, 1], [2, 2, 2], [3, 3]], "nominal") == pytest.approx(1.0)


def test_majority():
    assert majority(["craft", "craft", "general"]) == "craft"
    assert majority(["craft", "values", "general"]) is None
    assert majority([True, False, True]) is True
