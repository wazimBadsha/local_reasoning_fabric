from __future__ import annotations

import os

import httpx


class OllamaWebSearch:
    endpoint = "https://ollama.com/api/web_search"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("OLLAMA_API_KEY")
        if not self.api_key:
            raise RuntimeError("OLLAMA_API_KEY is not configured")

    def search(self, query: str, count: int = 5) -> list[dict]:
        response = httpx.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"query": query, "max_results": min(max(count, 1), 10)},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("results", data.get("web", {}).get("results", []))


class BraveSearch:
    endpoint = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("BRAVE_SEARCH_API_KEY")
        if not self.api_key:
            raise RuntimeError("BRAVE_SEARCH_API_KEY is not configured")

    def search(self, query: str, count: int = 5) -> list[dict]:
        headers = {"Accept": "application/json", "X-Subscription-Token": self.api_key}
        params = {"q": query, "count": min(max(count, 1), 10)}
        response = httpx.get(self.endpoint, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        return [
            {"title": item.get("title"), "url": item.get("url"), "description": item.get("description")}
            for item in data.get("web", {}).get("results", [])
        ]


def search_web(query: str, count: int = 5) -> list[dict]:
    provider = os.getenv("WEB_SEARCH_PROVIDER", "none").lower()
    if provider == "ollama":
        return OllamaWebSearch().search(query, count)
    if provider == "brave":
        return BraveSearch().search(query, count)
    raise RuntimeError("Set WEB_SEARCH_PROVIDER=ollama or WEB_SEARCH_PROVIDER=brave")
