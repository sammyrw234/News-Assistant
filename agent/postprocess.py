def clean_findings(result: dict, seen_urls: set) -> dict:
    """Drop invented URLs, drop findings left with no valid source,
    and fix confidence labels that no longer match the sources."""
    for f in result["findings"]:
        f["sources"] = [s for s in f["sources"] if s["url"] in seen_urls]
        if len(f["sources"]) < 2 and f["confidence"] == "multiple_sources":
            f["confidence"] = "single_source"
    result["findings"] = [f for f in result["findings"] if f["sources"]]
    return result