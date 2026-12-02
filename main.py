from agent.loop import run_agent
from agent.postprocess import clean_findings
from display import print_findings

if __name__ == "__main__":
    question = input("What do you want to learn about? ")
    result, seen_urls = run_agent(question)

    if result is None:
        print("Stopped: hit step limit wihtout a final answer.")
    else:
        print_findings(clean_findings(result, seen_urls))