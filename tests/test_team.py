"""Offline tests for the agent team.

Graph tests (marked with `needs_langgraph`) run the real LangGraph graph; they are skipped only if
langgraph is not installed. The agent and checklist tests run without it.
"""

import sys
import types

import pytest

from agent_team.checklist import passed, run_checklist, score
from agent_team.config import Settings
from agent_team.demo import DemoLLM, extract_topic
from agent_team.search import DemoSearch, WebSearch
from agent_team.team import Team

TASK = "Write a short market brief on plant-based snacks in Germany"
needs_langgraph = pytest.mark.skipif(
    __import__("importlib").util.find_spec("langgraph") is None, reason="langgraph not installed")

GOOD = """# Market brief: oat milk

## Summary
Oat milk is growing fast in Europe and a few brands lead. Price is the main barrier for buyers.

## Key findings
- The market is worth EUR 2.4 billion in 2026 [1]
- Three companies hold about 45% of the market [2]
- Online sales grow faster than in-store sales [3]

## Risks
- Private labels are 20 to 30% cheaper [2]
- New rules could raise costs by 3 to 5% [3]

## Recommendation
Start online with a mid-priced range and test demand before scaling up.
"""


class SpyLLM(DemoLLM):
    """The demo LLM, but it records every prompt each agent received."""

    def __init__(self):
        self.prompts: list[tuple[str, str]] = []

    def complete(self, system, user):
        self.prompts.append((system, user))
        return super().complete(system, user)

    def writer_prompts(self):
        return [u for s, u in self.prompts if "You are the writer" in s]


class StubbornWriter(SpyLLM):
    """A writer that ignores feedback: it always returns the same bad draft."""

    def complete(self, system, user):
        if "You are the writer" in system:
            self.prompts.append((system, user))
            return "# Draft\n\nSome text without any structure."
        return super().complete(system, user)


@pytest.fixture
def search():
    return DemoSearch(Settings().sources_path)


# ---------- checklist ----------
def test_good_draft_passes_the_checklist():
    checks = run_checklist(GOOD, n_sources=3, min_words=40, max_words=400)
    assert all(c.passed for c in checks), [c for c in checks if not c.passed]
    assert score(checks) == 10.0 and passed(checks)


def test_missing_section_and_bad_citations_fail_with_concrete_fixes():
    draft = GOOD.replace("## Risks", "## Other").replace("[3]", "[9]")
    checks = {c.name: c for c in run_checklist(draft, n_sources=3, min_words=40)}
    assert not checks["All sections"].passed and "'## Risks'" in checks["All sections"].fix
    assert not checks["Valid citations"].passed and "[9]" in checks["Valid citations"].fix
    assert not passed(list(checks.values()))


def test_uncited_key_finding_is_caught():
    draft = GOOD.replace("Three companies hold about 45% of the market [2]", "Three companies lead")
    checks = {c.name: c for c in run_checklist(draft, n_sources=3, min_words=40)}
    assert not checks["Every key finding cited"].passed
    assert "1 without one" in checks["Every key finding cited"].fix


# ---------- agents (no graph needed) ----------
def test_researcher_uses_fictional_demo_sources(search):
    out = Team(DemoLLM(), search).researcher({"task": TASK})
    assert len(out["queries"]) == 3 and len(out["sources"]) == 6
    assert all(s["url"].startswith("https://example.com/demo/") for s in out["sources"])
    assert all("fictional" in s["title"].lower() for s in out["sources"])
    assert "[6]" in out["notes"]


def test_writer_prompt_contains_reviewer_feedback(search):
    llm = SpyLLM()
    team = Team(llm, search)
    state = {"task": TASK, "notes": "- fact [1]", "sources": [], "round": 1, "draft": "old draft",
             "review": {"passed": False, "feedback": "- All sections: Add the missing section(s): '## Risks'"}}
    team.writer(state)
    prompt = llm.writer_prompts()[-1]
    assert "Reviewer feedback" in prompt and "'## Risks'" in prompt and "old draft" in prompt


def test_route_stops_on_pass_or_max_rounds():
    assert Team.route({"review": {"passed": True}, "round": 1, "max_rounds": 3}) == "approved"
    assert Team.route({"review": {"passed": False}, "round": 1, "max_rounds": 3}) == "revise"
    assert Team.route({"review": {"passed": False}, "round": 3, "max_rounds": 3}) == "max_rounds"


def test_extract_topic():
    assert extract_topic(TASK) == "plant-based snacks in Germany"
    assert extract_topic("e-bike rentals") == "e-bike rentals"


def test_web_search_maps_ddgs_results(monkeypatch):
    class FakeDDGS:
        def text(self, query, max_results=3):
            return [{"title": "T", "href": "https://x.test/a", "body": "B"}, {"title": "no url"}]

    monkeypatch.setitem(sys.modules, "ddgs", types.SimpleNamespace(DDGS=FakeDDGS))
    assert WebSearch().search("q") == [{"title": "T", "url": "https://x.test/a", "snippet": "B"}]


def test_web_search_failure_returns_no_sources(monkeypatch):
    class Broken:
        def text(self, *a, **k):
            raise RuntimeError("rate limited")

    monkeypatch.setitem(sys.modules, "ddgs", types.SimpleNamespace(DDGS=Broken))
    assert WebSearch().search("q") == []


# ---------- the LangGraph loop ----------
@needs_langgraph
def test_loop_ends_and_is_approved_after_feedback(search):
    llm = SpyLLM()
    state, turns = Team(llm, search).run(TASK, max_rounds=3)
    agents = [a for a, _ in turns]
    assert agents == ["researcher", "writer", "reviewer", "writer", "reviewer"]
    assert state["status"] == "approved" and state["round"] == 2
    first_review = turns[2][1]["review"]
    assert not first_review["passed"]
    assert "## Risks" in state["draft"] and "## Risks" not in state["drafts"][0]


@needs_langgraph
def test_reviewer_feedback_reaches_the_writer_through_the_graph(search):
    llm = SpyLLM()
    _, turns = Team(llm, search).run(TASK, max_rounds=3)
    feedback = turns[2][1]["review"]["feedback"]
    first, second = llm.writer_prompts()
    assert "Reviewer feedback" not in first
    assert feedback in second


@needs_langgraph
@pytest.mark.parametrize("max_rounds", [1, 2, 4])
def test_max_rounds_limit_stops_the_loop(search, max_rounds):
    llm = StubbornWriter()
    state, turns = Team(llm, search).run(TASK, max_rounds=max_rounds)
    assert [a for a, _ in turns].count("reviewer") == max_rounds
    assert len(llm.writer_prompts()) == max_rounds
    assert state["status"] == "stopped: max rounds reached" and state["round"] == max_rounds


def test_max_rounds_must_be_positive(search):
    with pytest.raises(ValueError):
        list(Team(DemoLLM(), search).stream(TASK, max_rounds=0))
