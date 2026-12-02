from tools.search import search_web
from tools.fetch import fetch_article

TOOL_SCHEMAS = [
    {
        "type": "function",
        "name": "search_web",
        "description": "Search the web for information from the past 7 days. Returns titles, "
                       "URLs and short snippets. Use topic 'news' for reporting on recent events "
                       "and 'general' for everything else (forums, blogs, docs, research).",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "topic": {"type": "string", "enum": ["general", "news"]},
                "domains": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Restrict to these sites, e.g. ['reddit.com'].",
                },
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "fetch_article",
        "description": "Fetch the full text of an article URL. Use when a snippet "
                       "isn't enough to verify or understand a story.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
]

TOOL_FUNCTIONS = {
    "search_web": search_web,
    "fetch_article": fetch_article,
}


def execute_tool(name: str, args: dict):
    try:
        return TOOL_FUNCTIONS[name](**args)
    except Exception as e:
        return {"error": str(e)}   # the model sees the failure and can adapt