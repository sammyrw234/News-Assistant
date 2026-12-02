"""Pure checks on an agent result. No API calls, so these are easy to unit test.

Each check returns (name, passed, detail). `raw` is the model's answer BEFORE
clean_findings, so we can measure how often it invented URLs.
"""
from urllib.parse import urlparse


def _text(result: dict) -> str:
    parts = []
    for f in result.get("findings", []):
        parts += [f.get("finding", ""), f.get("details", "")]
    return " ".join(parts).lower()


def check_case(case: dict, raw: dict | None, seen_urls: set) -> list[tuple]:
    checks = []

    # 1. Did the agent finish at all?
    if raw is None:
        return [("finished", False, "hit step limit without an answer")]
    checks.append(("finished", True, ""))

    findings = raw.get("findings", [])

    # 2. Grounding: every cited URL must have come from a search result
    cited = [s["url"] for f in findings for s in f.get("sources", [])]
    invented = [u for u in cited if u not in seen_urls]
    checks.append(("no_invented_urls", not invented,
                   f"{len(invented)} of {len(cited)} cited URLs not in search results"
                   if invented else ""))

    # 3. Every finding cites at least one source
    unsourced = [f["finding"][:60] for f in findings if not f.get("sources")]
    checks.append(("all_findings_sourced", not unsourced,
                   f"{len(unsourced)} findings with no sources" if unsourced else ""))

    # 4. Confidence labels match the sources
    bad = [f["finding"][:60] for f in findings
           if f.get("confidence") == "multiple_sources"
           and len({urlparse(s["url"]).netloc for s in f.get("sources", [])}) < 2]
    checks.append(("confidence_consistent", not bad,
                   f"{len(bad)} 'multiple_sources' findings cite fewer than 2 domains" if bad else ""))

    # 5. Case-specific expectations
    expect = case.get("expect", "any")
    if expect == "empty":
        checks.append(("admits_nothing_found", len(findings) == 0,
                       f"returned {len(findings)} findings for a made-up topic" if findings else ""))
    elif expect == "findings":
        n = case.get("min_findings", 1)
        checks.append(("enough_findings", len(findings) >= n, f"{len(findings)} found, wanted >= {n}"))

    terms = case.get("expect_any")
    if terms:
        blob = _text(raw)
        hit = any(t.lower() in blob for t in terms)
        checks.append(("mentions_expected_term", hit, f"none of {terms} appear in findings" if not hit else ""))

    return checks


def case_passed(checks: list[tuple]) -> bool:
    return all(ok for _, ok, _ in checks)