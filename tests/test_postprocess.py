from agent.postprocess import clean_findings


def test_drops_invented_urls_and_empty_findings():
    result = {"question": "q", "findings": [
        {"finding": "a", "details": "", "confidence": "single_source",
         "sources": [{"name": "Fake", "url": "https://made-up.example"}]},
        {"finding": "b", "details": "", "confidence": "single_source",
         "sources": [{"name": "AP", "url": "https://apnews.com/x"}]},
    ]}
    cleaned = clean_findings(result, {"https://apnews.com/x"})
    assert [f["finding"] for f in cleaned["findings"]] == ["b"]


def test_downgrades_confidence_when_a_source_is_dropped():
    result = {"question": "q", "findings": [
        {"finding": "a", "details": "", "confidence": "multiple_sources",
         "sources": [{"name": "AP", "url": "https://apnews.com/x"},
                     {"name": "Fake", "url": "https://made-up.example"}]},
    ]}
    cleaned = clean_findings(result, {"https://apnews.com/x"})
    assert cleaned["findings"][0]["confidence"] == "single_source"