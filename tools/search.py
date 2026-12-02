from config import tavily, TIME_SEARCH


def search_web(query: str, topic: str = "general",
               domains: list[str] | None = None) -> list[dict]:
    kwargs = {
        "query": query,
        "topic": topic,
        "time_range": TIME_SEARCH,   
        "max_results": 5,
    }
    if domains:
        kwargs["include_domains"] = domains
    res = tavily.search(**kwargs)
    return [
        {"title": r["title"], "url": r["url"], "snippet": r["content"]}
        for r in res["results"]
    ]