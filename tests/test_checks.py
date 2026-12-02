import json
from pathlib import Path

from evals.checks import check_case, case_passed

QUESTIONS = Path(__file__).parent / "evals" / "questions.json"


def f(finding, urls, confidence="single_source", details=""):
    return {"finding": finding, "details": details, "confidence": confidence,
            "sources": [{"name": "x", "url": u} for u in urls]}


def names(checks):
    return {n: ok for n, ok, _ in checks}


def test_questions_file_is_valid():
    cases = json.loads(QUESTIONS.read_text())
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    for c in cases:
        assert c["question"] and c["expect"] in {"findings", "empty", "any"}


def test_step_limit_fails():
    assert not case_passed(check_case({"expect": "any"}, None, set()))


def test_invented_url_is_caught():
    raw = {"findings": [f("a", ["https://real.com/1", "https://fake.com/2"])]}
    r = names(check_case({"expect": "any"}, raw, {"https://real.com/1"}))
    assert r["no_invented_urls"] is False


def test_nonsense_topic_must_be_empty():
    case = {"expect": "empty"}
    assert names(check_case(case, {"findings": []}, set()))["admits_nothing_found"]
    raw = {"findings": [f("made up", ["https://a.com"])]}
    assert not names(check_case(case, raw, {"https://a.com"}))["admits_nothing_found"]


def test_multiple_sources_needs_two_domains():
    raw = {"findings": [f("a", ["https://a.com/1", "https://a.com/2"], "multiple_sources")]}
    r = names(check_case({"expect": "any"}, raw, {"https://a.com/1", "https://a.com/2"}))
    assert r["confidence_consistent"] is False


def test_expected_term():
    raw = {"findings": [f("Anthropic shipped a thing", ["https://a.com"])]}
    seen = {"https://a.com"}
    assert names(check_case({"expect": "any", "expect_any": ["anthropic"]}, raw, seen))["mentions_expected_term"]
    assert not names(check_case({"expect": "any", "expect_any": ["openai"]}, raw, seen))["mentions_expected_term"]