"""Hallucination judge: is each finding backed by what the agent actually read?

HOW IT WORKS
  For every finding the agent produced, we ask a second model one question:
  "Is every claim in this finding supported by the text the agent retrieved?"

WHAT THE JUDGE SEES
  - the finding (headline + details)
  - the retrieved text for each source that finding cites
    (a search snippet, or the full article if the agent fetched it)
  It never sees the open web, so "unsupported" means "not in anything the agent read".
  It does not mean "false in the real world".

WHAT IT IGNORES
  How trustworthy the sources are. That is the job of quality.py.
"""
import json
from urllib.parse import urlparse

from config import client as default_client, HALLUCINATION_JUDGE_MODEL

MAX_EVIDENCE_CHARS = 6000   # per source, to keep each judge call small

# ---------------------------------------------------------------------------
# What we tell the judge, and the exact shape of its answer
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a strict fact-checking judge for a research assistant.

You receive one FINDING (a headline and details) and the EVIDENCE for each source it cites.
The evidence is the only text the assistant retrieved. Judge ONLY against that evidence,
never against your own knowledge of the world.

Decide whether the claims in the finding are supported:
- "supported": every factual claim (names, numbers, dates, causes) appears in the evidence.
- "partially_supported": the main claim is supported, but some detail is not in the evidence.
- "unsupported": a main claim is missing from the evidence, or contradicted by it.
- "no_evidence": none of the cited sources has usable text.

List each unsupported or contradicted claim in unsupported_claims, quoting the claim.
Snippets are short, so do not penalize reasonable paraphrase. Penalize only added facts.
Do not comment on how trustworthy the sources are."""

OUTPUT_FORMAT = {
    "type": "json_schema",
    "name": "hallucination_verdict",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "grounding": {
                "type": "string",
                "enum": ["supported", "partially_supported", "unsupported", "no_evidence"],
            },
            "unsupported_claims": {"type": "array", "items": {"type": "string"}},
            "reasoning": {"type": "string"},
        },
        "required": ["grounding", "unsupported_claims", "reasoning"],
        "additionalProperties": False,
    },
}

# Verdicts that count as a hallucination when we compute rates and checks.
BAD_VERDICTS = ("unsupported", "no_evidence")


# ---------------------------------------------------------------------------
# Judging
# ---------------------------------------------------------------------------

def build_input(finding: dict, evidence: dict[str, str]) -> str:
    """Build the text the judge reads for one finding. Pure function, no API call.

    `evidence` maps url -> the text the agent retrieved for that url.
    """
    lines = [
        f"FINDING: {finding['finding']}",
        f"DETAILS: {finding['details']}",
        "",
        "EVIDENCE:",
    ]
    for source in finding["sources"]:
        text = evidence.get(source["url"], "")[:MAX_EVIDENCE_CHARS]
        if not text:
            text = "(no text retrieved for this source)"
        domain = urlparse(source["url"]).netloc.removeprefix("www.")
        lines.append(f"--- source: {source['name']} | {domain} | {source['url']}")
        lines.append(text)
    return "\n".join(lines)


def judge_finding(finding: dict, evidence: dict[str, str],
                  client=default_client, model: str = HALLUCINATION_JUDGE_MODEL) -> dict:
    """Judge ONE finding. Returns the verdict dict (with the finding text added)."""
    response = client.responses.create(
        model=model,
        instructions=SYSTEM_PROMPT,
        input=build_input(finding, evidence),
        text={"format": OUTPUT_FORMAT},
        max_output_tokens=4000,
    )
    verdict = json.loads(response.output_text)
    verdict["finding"] = finding["finding"]
    return verdict


def judge_findings(result: dict | None, evidence: dict[str, str],
                   client=default_client, model: str = HALLUCINATION_JUDGE_MODEL) -> list[dict]:
    """Judge every finding in an agent result. Makes one model call per finding."""
    if not result:
        return []
    return [judge_finding(finding, evidence, client, model) for finding in result["findings"]]


# ---------------------------------------------------------------------------
# Turning verdicts into numbers and pass/fail checks
# ---------------------------------------------------------------------------

def summarize(verdicts: list[dict]) -> dict:
    """Count verdicts and compute the hallucination rate."""
    total = len(verdicts)
    unsupported = sum(1 for v in verdicts if v["grounding"] in BAD_VERDICTS)
    partial = sum(1 for v in verdicts if v["grounding"] == "partially_supported")
    return {
        "findings_judged": total,
        "unsupported": unsupported,
        "partially_supported": partial,
        "hallucination_rate": round(unsupported / total, 2) if total else 0.0,
    }


def checks(verdicts: list[dict]) -> list[tuple]:
    """Return [(check_name, passed, detail)], the same shape as evals/checks.py.

    The case fails if any finding is unsupported.
    """
    if not verdicts:
        return []
    bad = [v["finding"][:60] for v in verdicts if v["grounding"] in BAD_VERDICTS]
    detail = f"{len(bad)}/{len(verdicts)} findings unsupported: {bad}" if bad else ""
    return [("judge_grounded", not bad, detail)]