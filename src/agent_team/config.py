"""Settings from environment variables (or a .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

REPO_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str):
    return field(default_factory=lambda: os.getenv(name, default))


@dataclass
class Settings:
    provider: str = _env("LLM_PROVIDER", "gemini")  # gemini | ollama | demo
    gemini_model: str = _env("GEMINI_MODEL", "gemini-2.5-flash")
    ollama_model: str = _env("OLLAMA_MODEL", "llama3.1:8b")
    ollama_url: str = _env("OLLAMA_BASE_URL", "http://localhost:11434")
    search: str = _env("SEARCH", "auto")  # web (ddgs, no key) | demo (fictional sources) | auto
    sources_path: str = _env("DEMO_SOURCES_PATH", str(REPO_ROOT / "demo_data" / "sources.json"))
    max_rounds: int = field(default_factory=lambda: int(os.getenv("MAX_ROUNDS", "3")))
    max_sources: int = field(default_factory=lambda: int(os.getenv("MAX_SOURCES", "6")))

    def search_mode(self) -> str:
        """'auto' means: fictional demo sources in demo mode, real web search otherwise."""
        if self.search == "auto":
            return "demo" if self.provider == "demo" else "web"
        return self.search
