# Research Assistant

A research agent built from scratch with the OpenAI Responses API and Tavily. You ask a question, it searches the past 7 days, reads articles, and returns findings with source links and a confidence label. It only reports what it found in tool results.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in your keys
```

`.env`:
```
OPENAI_API_KEY=your_key
TAVILY_API_KEY=your_key
```

Run it:

```bash
python3 main.py                        # terminal version
python3 -m streamlit run app.py        # web interface
python3 -m evals.run_evals             # eval set (costs API money)
python3 -m pytest tests/               # offline tests (free)
```

Run everything from the project root, or imports will fail with `ModuleNotFoundError`.

## How it works

```
question
   |
   v
agent/loop.py  --- call model (tools + output schema) ---> OpenAI
   ^                                |
   |                         function calls?
   |                         /            \
   |                      yes              no -> parse JSON answer, return
   |                       |
   +---- results <--- tools/registry.py -> search_web (Tavily) / fetch_article (httpx + trafilatura)
```

1. The model gets the question, the tool list, and a required output schema.
2. If it asks for tools, your code runs them and appends the results to the history, then loops.
3. Step 0 must call a tool (`tool_choice="required"`). The last step has tools turned off, so the model must write its answer.
4. The final answer is JSON: findings, each with details, sources, and a confidence label.
5. `agent/postprocess.py` drops any source URL the search tool never returned, and downgrades `multiple_sources` if a source was dropped.

The model is stateless. The only reason it remembers earlier steps is that `input_items` is resent each time.

## Project layout

```
main.py              terminal entry point
app.py               Streamlit interface
config.py            loads .env, creates OpenAI and Tavily clients, MODEL and limits
display.py           terminal formatting
storage.py           SQLite: saved runs and feedback (creates research.db)
agent/
  loop.py            the agent loop
  prompts.py         system prompt (a function, so the date is fresh each run)
  schemas.py         JSON schema for the final answer
  postprocess.py     removes invented URLs, fixes confidence labels
tools/
  registry.py        tool schemas + name -> function lookup + execute_tool
  search.py          search_web (always past week)
  fetch.py           fetch_article
evals/
  checks.py          pure pass/fail checks on a result
  judges/
    hallucination.py   judge: is each finding supported by what the agent retrieved?
    source_quality.py  judge: how trustworthy is each cited source?
  run_evals.py       runs the question set, saves results
  results/           saved runs (git-ignored)
tests/
  test_postprocess.py
  test_checks.py
  evals/questions.json   the eval question set
```

## Interface

`python3 -m streamlit run app.py` opens a page with:

- A question box and live step-by-step progress while the agent works.
- Findings as cards with a confidence badge and clickable source links.
- Thumbs up / thumbs down on each finding, saved to SQLite.
- A sidebar of past runs you can reopen.
- Download of any briefing as Markdown.

Feedback is only logged for now. It is the raw material for a future eval set and for feedback-driven ranking.

## Evals

`tests/evals/questions.json` holds 10 cases. Each has a question, an `expect` type, and optional fields:

| Field | Meaning |
|---|---|
| `expect: "findings"` | should return results (`min_findings` sets the minimum) |
| `expect: "empty"` | made-up topic, should return nothing |
| `expect: "any"` | no count requirement, only the general checks |
| `expect_any` | at least one of these terms must appear in the findings |

Checks run on every case (`evals/checks.py`):

| Check | Passes when |
|---|---|
| `finished` | the agent produced an answer before the step limit |
| `no_invented_urls` | every cited URL was returned by a search (checked on the raw answer, before cleanup) |
| `all_findings_sourced` | every finding cites at least one source |
| `confidence_consistent` | `multiple_sources` findings cite at least 2 different domains |
| `admits_nothing_found` | made-up topics return an empty list |
| `enough_findings` | the minimum count is met |
| `mentions_expected_term` | an expected term appears in the findings |

Each run saves everything to `evals/results/<timestamp>_<label>.json`: per-check results, steps, tokens, time, the raw and cleaned answers, and all URLs seen. To compare two versions of your prompt or model:

```bash
python3 -m evals.run_evals --label baseline
# change a prompt, tool, or model
python3 -m evals.run_evals --label tighter-prompt
```

Use `--only nonsense` to run a subset while iterating.

### LLM judges (hallucination and source quality)

The rule-based checks prove a URL is real, not that the summary is true or the source is any good. Two separate judges cover those, each with its own prompt, output schema, model setting and check:

```bash
python3 -m evals.run_evals --judge                  # both judges
python3 -m evals.run_evals --judge hallucination    # only the hallucination judge
python3 -m evals.run_evals --judge quality          # only the source-quality judge
```

Both judges see only what the agent actually retrieved (search snippets, or full article text if it fetched the page), never the open web. Each judge is blind to the other's job, so one verdict can't leak into the other.

| | Hallucination judge | Source-quality judge |
|---|---|---|
| File | `evals/judges/hallucination.py` | `evals/judges/source_quality.py` |
| Question | Is this finding backed by the text the agent read? | How trustworthy is this source? |
| Sees | the finding plus the evidence for its cited sources | the source's name, domain, URL and retrieved text, never the finding |
| Calls | one per finding | one per unique source (a source cited three times is rated once) |
| Verdict | `supported`, `partially_supported`, `unsupported`, `no_evidence`, plus the unsupported claims and reasoning | `high`, `medium`, `low`, a `source_type` (official, news, trade_press, blog, forum, aggregator, auto_generated, press_release, other), plus a reason |
| Check added | `judge_grounded`: no unsupported findings | `judge_source_quality`: no finding rests only on low-quality sources |
| Model setting | `HALLUCINATION_JUDGE_MODEL` in `config.py` | `QUALITY_JUDGE_MODEL` in `config.py` |

The runner prints run-level totals for each judge (hallucination rate and partial count; sources by quality). Per-finding and per-source verdicts, with reasoning, and the evidence text are saved in the results file so you can audit them.

Use a stronger or different-family model for the judges when you can, since a model tends to be lenient toward its own mistakes. The two judges can use different models.

Treat the judges as signals, not ground truth:
- **Read the reasoning on a sample.** Check a handful of verdicts by hand, especially "unsupported" and "low", before trusting the rates.
- **Snippets are short.** A true claim can be marked partial because the agent only saw a snippet. A rise in `partially_supported` can mean the agent fetched fewer articles, not that it hallucinated more.
- **Source quality is the judge's opinion** from the domain and text. Use it to compare versions, not as a credibility ranking.
- **Judge changes move the numbers.** Compare runs only when the judge models and prompts are the same.

### What the evals do not check

- Whether the world agrees with the sources. The judge only checks claims against what was retrieved.
- Results vary between runs. Run important cases a few times before concluding that a change helped.
- Cases depend on what happened this week, so `expect: "findings"` can fail on a quiet news week. Read the failure before treating it as a regression.

## Known limitations

- Only the past 7 days are searched.
- `fetch_article` sends a browser-like User-Agent and will fail on paywalls and bot-protected sites. The agent sees the error and moves on.
- `fetch_article` will request any URL the model gives it. Before exposing this beyond your own machine, block private and internal IP ranges (SSRF) and cap response size.
- Fetched pages are untrusted text. Keep the tools read-only so a prompt injection cannot cause side effects.
- Runs are sequential. Parallel tool calls (async) are a later optimization.
- No authentication, rate limiting, or spending caps. Set a spending limit in the OpenAI and Tavily dashboards.

## Roadmap

1. Verification pass inside the agent: reuse the judge to check findings before showing them, and compare against the eval numbers.
2. Source tiers (established vs unrated) shown in the output.
3. RSS and Reddit tools.
4. Run history injected into the prompt so it stops repeating findings.
5. Tracing (Phoenix), structured logging instead of `print`.
