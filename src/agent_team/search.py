"""Search tools for the researcher.

- `WebSearch`: real web search with the free `ddgs` package (DuckDuckGo and others, no API key).
- `DemoSearch`: FICTIONAL demo sources from demo_data/sources.json, so demos and tests run offline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol

Source = dict  # {"title": str, "url": str, "snippet": str}


class Search(Protocol):
    def search(self, query: str, max_results: int = 3) -> list[Source]: ...


class WebSearch:
    def search(self, query: str, max_results: int = 3) -> list[Source]:
        from ddgs import DDGS

        try:
            results = DDGS().text(query, max_results=max_results) or []
        except Exception:  # network problems or rate limits: the researcher just gets fewer sources
            return []
        return [{"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
                for r in results if r.get("href")]


DEMO_SUFFIXES = re.compile(r"\s+(market size|competitors|trends and risks|trends|risks)$", re.IGNORECASE)


class DemoSearch:
    """Returns fictional sources whose 'kind' matches the query, with the topic filled in."""

    def __init__(self, path: str | Path):
        self.sources = json.loads(Path(path).read_text(encoding="utf-8"))

    def search(self, query: str, max_results: int = 3) -> list[Source]:
        q = query.lower()
        topic = DEMO_SUFFIXES.sub("", query.strip()) or query
        kinds = [k for k in ("size", "competitors", "trends", "risks") if k in q] or ["size"]
        hits = [s for s in self.sources if s["kind"] in kinds][:max_results]
        return [{"title": s["title"].format(topic=topic), "url": s["url"],
                 "snippet": s["snippet"].format(topic=topic)} for s in hits]


def build_search(mode: str, sources_path: str) -> Search:
    if mode == "web":
        return WebSearch()
    if mode == "demo":
        return DemoSearch(sources_path)
    raise ValueError(f"Unknown SEARCH '{mode}'. Use web, demo or auto.")
