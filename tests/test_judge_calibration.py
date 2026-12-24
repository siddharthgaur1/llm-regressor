import importlib.util
from pathlib import Path

import pytest

DIR = Path(__file__).parents[1] / "examples" / "judge-calibration"
spec = importlib.util.spec_from_file_location("calibrate", DIR / "calibrate.py")
calibrate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibrate)


def rows(*pairs):
    return [{"good": g, "bad": b} for g, b in pairs]


def test_a_perfect_judge_and_a_blind_one():
    assert calibrate.balanced_accuracy(rows((1.0, 0.0), (0.9, 0.2)), 0.7) == 1.0
    assert calibrate.balanced_accuracy(rows((0.8, 0.8), (0.1, 0.1)), 0.7) == 0.5


def test_best_threshold_prefers_the_default_when_several_are_equal():
    assert calibrate.best_threshold(rows((1.0, 0.0))) == 0.7
    assert calibrate.best_threshold(rows((0.4, 0.2), (0.5, 0.1))) == 0.4


@pytest.mark.parametrize("before, after, flagged", [
    (0.9, 0.6, True),    # below the threshold
    (1.0, 0.75, True),   # above it, but a drop of 25%
    (0.9, 0.8, False),
    (0.0, 0.8, False),   # no baseline to compare a drop with
])
def test_dropped_follows_the_default_rules(before, after, flagged):
    assert calibrate.dropped(before, after) is flagged


def test_the_readme_table_matches_the_stored_scores(capsys):
    calibrate.report()
    assert capsys.readouterr().out.strip() in (DIR / "README.md").read_text(encoding="utf-8")


def test_every_judge_scored_the_same_200_items():
    items = [{(r["check"], r["item"]) for r in calibrate.read(p)} for p in (DIR / "scores").glob("*.jsonl")]
    assert len(items) == 2 and all(len(i) == 200 and i == items[0] for i in items)
