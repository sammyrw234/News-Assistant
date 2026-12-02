import httpx
import trafilatura


def fetch_article(url: str) -> dict:
    resp = httpx.get(url, follow_redirects=True, timeout=15,
                     headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    text = trafilatura.extract(resp.text) or ""
    return {"url": url, "text": text[:6000]} 