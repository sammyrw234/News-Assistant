

def print_findings(result):
    print(f"\n=== {result['question']} ===\n")
    if not result["findings"]:
        print("No findings. The agent didn't find anything relevant.")
        return
    for i, f in enumerate(result["findings"], 1):
        print(f"{i}. {f['finding']}  [{f['confidence']}]")
        print(f"   {f['details']}")
        for s in f["sources"]:
            print(f"   - {s['name']}: {s['url']}")
        print()