import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from factory_check import CHECKS, EXAMPLE_ANSWERS, evaluate, render_report


def test_all_pass_scores_100():
    answers = {c[0]: True for c in CHECKS}
    result = evaluate(answers)
    assert result.score == 100
    assert result.failed == []


def test_none_pass_scores_0():
    result = evaluate({})
    assert result.score == 0
    assert "DO NOT PROCEED" in result.grade


def test_example_is_medium_or_better():
    result = evaluate(EXAMPLE_ANSWERS)
    assert 65 <= result.score <= 90
    failed_ids = {f[0] for f in result.failed}
    assert failed_ids == {"trade_assurance", "qc_plan"}


def test_report_lists_gaps_with_notes():
    report = render_report(evaluate(EXAMPLE_ANSWERS), "Example Factory Co.")
    assert "Example Factory Co." in report
    assert "Why it matters" in report
    assert "/100" in report
