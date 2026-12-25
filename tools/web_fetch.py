from __future__ import annotations

import re

import httpx


def fetch_url(url: str, max_chars: int = 30000) -> dict:
    if not url.startswith(("http://", "https://")):
        raise ValueError("only http/https URLs are supported")
    response = httpx.get(url, timeout=30, follow_redirects=True, headers={"User-Agent": "LocalReasoningFabric/0.1"})
    response.raise_for_status()
    text = response.text
    text = re.sub(r"<script[\s\S]*?</script>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return {"url": str(response.url), "status": response.status_code, "text": text[:max_chars]}
