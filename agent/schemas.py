RESEARCH_FORMAT = {
    "type": "json_schema",
    "name": "research_findings",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "question": {"type": "string"},
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "finding": {"type": "string", "description": "One-sentence takeaway"},
                        "details": {"type": "string",
                                    "description": "2-3 sentences of supporting detail from the sources"},
                        "sources": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "url": {"type": "string"},
                                },
                                "required": ["name", "url"],
                                "additionalProperties": False,
                            },
                        },
                        "confidence": {
                            "type": "string",
                            "enum": ["multiple_sources", "single_source", "sources_conflict"],
                        },
                    },
                    "required": ["finding", "details", "sources", "confidence"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["question", "findings"],
        "additionalProperties": False,
    },
}