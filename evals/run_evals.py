"""Run the eval set against the agent and save the results.

    python3 -m evals.run_evals                 # all cases
    python3 -m evals.run_evals --only nonsense # cases whose id contains "nonsense"
    python3 -m evals.run_evals --label gpt5-mini-v2
    python3 -m evals.run_evals --judge                 # both judges
    python3 -m evals.run_evals --judge hallucination   # only the hallucination judge
    python3 -m evals.run_evals --judge quality         # only the source-quality judge

Results go to evals/results/<timestamp>_<label>.json so you can compare runs.
Each run costs real API money, so use --only while iterating.
"""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from agent.loop import run_agent
from agent.postprocess import clean_findings
from config import MODEL, HALLUCINATION_JUDGE_MODEL, QUALITY_JUDGE_MODEL
from evals.checks import check_case, case_passed
from evals.judges import hallucination, source_quality

HERE = Path(__file__).parent
QUESTIONS = HERE.parent / "tests" / "evals" / "questions.json"
RESULTS_DIR = HERE / "results"


def run_case(case: dict, judges: set | None = None) -> dict:
    judges = judges or set()
    stats = {}
    start = time.time()
    try:
        raw, seen = run_agent(case["question"], stats=stats, verbose=False)
        error = None
    except Exception as e:           # an API error shouldn't kill the whole eval run
        raw, seen, error = None, set(), str(e)

    checks = check_case(case, raw, seen) if error is None else [("finished", False, error)]
    cleaned = clean_findings(json.loads(json.dumps(raw)), seen) if raw else None

    evidence = stats.get("evidence", {})
    h_verdicts, h_summary, q_verdicts, q_summary = [], None, {}, None
    if cleaned and cleaned["findings"]:
        if "hallucination" in judges:
            try:
                h_verdicts = hallucination.judge_findings(cleaned, evidence)
                h_summary = hallucination.summarize(h_verdicts)
                checks += hallucination.checks(h_verdicts)
            except Exception as e:       # a judge failure is not an agent failure
                checks.append(("hallucination_judge_ran", False, f"judge error: {e}"))
        if "quality" in judges:
            try:
                q_verdicts = source_quality.judge_sources(cleaned, evidence)
                q_summary = source_quality.summarize(cleaned, q_verdicts)
                checks += source_quality.checks(cleaned, q_verdicts)
            except Exception as e:
                checks.append(("quality_judge_ran", False, f"judge error: {e}"))
    return {
        "id": case["id"],
        "question": case["question"],
        "passed": case_passed(checks),
        "checks": [{"name": n, "passed": ok, "detail": d} for n, ok, d in checks],
        "seconds": round(time.time() - start, 1),
        "steps": stats.get("steps"),
        "input_tokens": stats.get("input_tokens"),
        "output_tokens": stats.get("output_tokens"),
        "hallucination_summary": h_summary,
        "hallucination_verdicts": h_verdicts,
        "quality_summary": q_summary,
        "quality_verdicts": q_verdicts,
        "evidence": evidence,
        "raw_result": raw,
        "cleaned_result": cleaned,
        "seen_urls": sorted(seen),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="run only cases whose id contains this text")
    parser.add_argument("--label", default="run")
    parser.add_argument("--judge", nargs="?", const="all", choices=["all", "hallucination", "quality"],
                        help="run LLM judges: 'hallucination' (one call per finding), "
                             "'quality' (one call per unique source), or 'all' (default if no value)")
    args = parser.parse_args()

    cases = json.loads(QUESTIONS.read_text())
    if args.only:
        cases = [c for c in cases if args.only in c["id"]]

    judges = {"hallucination", "quality"} if args.judge == "all" else ({args.judge} if args.judge else set())

    results = []
    for i, case in enumerate(cases, 1):
        print(f"\n[{i}/{len(cases)}] {case['id']}: {case['question']}")
        r = run_case(case, judges)
        results.append(r)
        print(f"   {'PASS' if r['passed'] else 'FAIL'}  "
              f"({r['seconds']}s, {r['steps']} steps, {r['input_tokens']} in / {r['output_tokens']} out tokens)")
        for c in r["checks"]:
            if not c["passed"]:
                print(f"     x {c['name']}: {c['detail']}")

    passed = sum(r["passed"] for r in results)
    print(f"\n=== {passed}/{len(results)} cases passed ===")

    if "hallucination" in judges:
        h = [v for r in results for v in r["hallucination_verdicts"]]
        if h:
            t = hallucination.summarize(h)
            print(f"Hallucination judge ({HALLUCINATION_JUDGE_MODEL}): {t['unsupported']}/{t['findings_judged']} "
                  f"findings unsupported ({t['hallucination_rate']:.0%}), {t['partially_supported']} partial")
    if "quality" in judges:
        q = [r["quality_summary"] for r in results if r["quality_summary"]]
        if q:
            tot = {k: sum(x[k] for x in q) for k in q[0]}
            print(f"Quality judge ({QUALITY_JUDGE_MODEL}): {tot['sources_judged']} sources: "
                  f"{tot['high_quality_sources']} high, {tot['medium_quality_sources']} medium, "
                  f"{tot['low_quality_sources']} low; "
                  f"{tot['findings_with_only_low_quality_sources']} findings rest only on low-quality sources")

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{args.label}.json"
    out.write_text(json.dumps({
        "model": MODEL,
        "hallucination_judge_model": HALLUCINATION_JUDGE_MODEL if "hallucination" in judges else None,
        "quality_judge_model": QUALITY_JUDGE_MODEL if "quality" in judges else None,
        "label": args.label, "results": results}, indent=2))
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()