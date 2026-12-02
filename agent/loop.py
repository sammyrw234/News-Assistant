import json

from config import client, MODEL, MAX_STEPS, MAX_OUTPUT_TOKENS
from agent.prompts import build_system_prompt
from agent.schemas import RESEARCH_FORMAT
from tools.registry import TOOL_SCHEMAS, execute_tool

def run_agent(question: str, max_steps: int = MAX_STEPS):
    system = build_system_prompt()
    input_items = [{"role": "user", "content": question}]
    seen_urls = set()   # every URL the search tool actually returned

    for step in range(max_steps):
        if step == max_steps - 1:
            tool_choice = "none"        
        elif step == 0:
            tool_choice = "required"    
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
        input_items += response.output

        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return json.loads(response.output_text), seen_urls

        for call in calls:
            args = json.loads(call.arguments)
            print(f"[step {step}] {call.name}({args})")
            result = execute_tool(call.name, args)

            if call.name == "search_web" and isinstance(result, list):
                seen_urls.update(r["url"] for r in result)

            input_items.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps(result),
            })

    return None, seen_urls