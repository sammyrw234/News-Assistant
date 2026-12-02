import storage
from agent.loop import run_agent
from agent.postprocess import clean_findings
from display import print_findings

if __name__ == "__main__":
    question = input("What do you want to learn about? ")
    stats = {}
    result, seen_urls = run_agent(question, stats=stats)

    if result is None:
        print("Stopped: hit step limit wihtout a final answer.")
    else:
        cleaned = clean_findings(result, seen_urls)
        print(cleaned)
        run_id = storage.save_run(question, cleaned, stats)
        print(f"(saved as run #{run_id}, {stats['steps']} steps, "
              f"{stats['input_tokens'] + stats['output_tokens']:,} tokens)")
