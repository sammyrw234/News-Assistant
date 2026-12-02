import json

from config import client, MODEL, MAX_STEPS, MAX_OUTPUT_TOKENS, TIME_SEARCH
from agent.prompts import build_system_prompt
from agent.schemas import RESEARCH_FORMAT
from tools.registry import TOOL_SCHEMAS, execute_tool


def describe_result(result) -> str:
    """One-line summary of a tool result for the terminal trace, so failures are visible."""
    if isinstance(result, dict) and "error" in result:
        return f"ERROR: {result['error']}"
    if isinstance(result, list):
        return f"{len(result)} results" + ("  (EMPTY)" if not result else "")
    if isinstance(result, dict) and "text" in result:
        return f"{len(result['text'])} characters of article text"
    return str(result)[:100]


def run_agent(question: str, max_steps: int = MAX_STEPS, on_step=None,
              stats: dict | None = None, verbose: bool = True):
    """Run the research loop.

    on_step(step, tool_name, args): optional callback, used by the UI for live progress.
    stats: optional dict that gets filled with steps and token counts (used by evals).
    verbose: print each tool call to the terminal.
    Returns (result_dict_or_None, seen_urls).
    """
    stats = stats if stats is not None else {}
    # evidence maps url -> the text the agent actually saw (snippet, or full text if fetched).
    # The judge uses it to check claims against what was really retrieved.
    evidence: dict[str, str] = {}
    stats.update(steps=0, input_tokens=0, output_tokens=0, evidence=evidence)

    system = build_system_prompt(time_window=TIME_SEARCH, max_steps=max_steps)
    input_items = [{"role": "user", "content": question}]
    seen_urls = set()   # every URL the search tool actually returned

    for step in range(max_steps):
        if step == max_steps - 1:
            tool_choice = "none"        # last step: no more tools, write the answer
        elif step == 0:
            tool_choice = "required"    # first step: must search
        else:
            tool_choice = "auto"

        response = client.responses.create(
            model=MODEL,
            instructions=system,
            tools=TOOL_SCHEMAS,
            input=input_items,
            text={"format": RESEARCH_FORMAT},
            tool_choice=tool_choice,
            max_output_tokens=MAX_OUTPUT_TOKENS,
        )
        stats["steps"] = step + 1
        if response.usage:
            stats["input_tokens"] += response.usage.input_tokens
            stats["output_tokens"] += response.usage.output_tokens

        input_items += response.output

        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return json.loads(response.output_text), seen_urls

        for call in calls:
            args = json.loads(call.arguments)
            if verbose:
                print(f"[step {step}] {call.name}({args})")
            if on_step:
                on_step(step, call.name, args)
            result = execute_tool(call.name, args)
            if verbose:
                print(f"           -> {describe_result(result)}")

            if call.name == "search_web" and isinstance(result, list):
                seen_urls.update(r["url"] for r in result)
                for r in result:
                    evidence.setdefault(r["url"], r.get("snippet", ""))
            elif call.name == "fetch_article" and isinstance(result, dict) and "text" in result:
                evidence[result["url"]] = result["text"]   # full text beats the snippet

            input_items.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps(result),
            })

    return None, seen_urls