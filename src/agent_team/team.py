"""The team: researcher -> writer -> reviewer, with a feedback loop, built as a LangGraph state graph.

    START -> researcher -> writer -> reviewer --(passed)------------> END
                             ^          |
                             +-(revise)-+   (until it passes or max_rounds is reached)

Every node returns only the state keys it changes. The reviewer's feedback is stored in the state,
and the writer puts it into its prompt in the next round.
"""

from __future__ import annotations

import operator
from typing import Annotated, Iterator, TypedDict

from .checklist import Check, feedback_text, passed, run_checklist, score
from .llm import LLM, parse_json
from .prompts import (
    PLAN_SYSTEM,
    PLAN_USER,
    RESEARCH_SYSTEM,
    RESEARCH_USER,
    REVIEW_SYSTEM,
    REVIEW_USER,
    WRITER_REVISION,
    WRITER_SYSTEM,
    WRITER_USER,
)
from .search import Search


class TeamState(TypedDict, total=False):
    task: str
    max_rounds: int
    queries: list[str]
    sources: list[dict]
    notes: str
    draft: str
    round: int
    review: dict
    drafts: Annotated[list[str], operator.add]  # every draft, so the UI can show how it improved
    status: str


def format_sources(sources: list[dict]) -> str:
    return "\n".join(f"[{i}] {s['title']} ({s['url']})\n{s['snippet']}" for i, s in enumerate(sources, start=1))


class Team:
    def __init__(self, llm: LLM, search: Search, max_sources: int = 6, min_words: int = 150,
                 max_words: int = 400, pass_score: float = 8.0):
        self.llm = llm
        self.search = search
        self.max_sources = max_sources
        self.min_words = min_words
        self.max_words = max_words
        self.pass_score = pass_score

    # ---------- agents (graph nodes) ----------
    def researcher(self, state: TeamState) -> dict:
        plan = parse_json(self.llm.complete(PLAN_SYSTEM, PLAN_USER.format(task=state["task"])), {})
        queries = [q for q in (plan.get("queries") if isinstance(plan, dict) else None) or [state["task"]] if q][:3]
        sources, seen = [], set()
        for query in queries:
            for s in self.search.search(query, max_results=3):
                if s["url"] not in seen and len(sources) < self.max_sources:
                    seen.add(s["url"])
                    sources.append(s)
        if not sources:
            return {"queries": queries, "sources": [], "notes": "No sources were found."}
        notes = self.llm.complete(RESEARCH_SYSTEM, RESEARCH_USER.format(task=state["task"],
                                                                        sources=format_sources(sources)))
        return {"queries": queries, "sources": sources, "notes": notes}

    def writer(self, state: TeamState) -> dict:
        system = WRITER_SYSTEM.format(min_words=self.min_words, max_words=self.max_words)
        user = WRITER_USER.format(task=state["task"], notes=state.get("notes", ""),
                                  sources=format_sources(state.get("sources", [])))
        review = state.get("review")
        if review and not review.get("passed"):  # the feedback loop: last draft + reviewer feedback
            user += WRITER_REVISION.format(round=state.get("round", 0), draft=state.get("draft", ""),
                                           feedback=review["feedback"])
        draft = self.llm.complete(system, user)
        return {"draft": draft, "drafts": [draft], "round": state.get("round", 0) + 1}

    def reviewer(self, state: TeamState) -> dict:
        draft = state["draft"]
        checks = run_checklist(draft, len(state.get("sources", [])), self.min_words, self.max_words)
        judged = parse_json(self.llm.complete(REVIEW_SYSTEM, REVIEW_USER.format(task=state["task"], draft=draft)), {})
        judged = judged if isinstance(judged, dict) else {}
        checks += [
            Check("Answers the task", bool(judged.get("answers_task", False)), "Answer the task directly."),
            Check("Clear for a manager", bool(judged.get("clear", False)), "Use shorter sentences and plain words.",
                  must=False),
        ]
        ok = passed(checks, self.pass_score)
        review = {"round": state["round"], "score": score(checks), "passed": ok,
                  "checks": [c.to_dict() for c in checks],
                  "feedback": feedback_text(checks, str(judged.get("comments", "")))}
        if ok:
            status = "approved"
        elif state["round"] >= state.get("max_rounds", 3):
            status = "stopped: max rounds reached"
        else:
            status = "revising"
        return {"review": review, "status": status}

    @staticmethod
    def route(state: TeamState) -> str:
        """After each review: finish if approved or out of rounds, otherwise back to the writer."""
        if state["review"]["passed"]:
            return "approved"
        if state["round"] >= state.get("max_rounds", 3):
            return "max_rounds"
        return "revise"

    # ---------- graph ----------
    def build_graph(self):
        from langgraph.graph import END, START, StateGraph

        graph = StateGraph(TeamState)
        graph.add_node("researcher", self.researcher)
        graph.add_node("writer", self.writer)
        graph.add_node("reviewer", self.reviewer)
        graph.add_edge(START, "researcher")
        graph.add_edge("researcher", "writer")
        graph.add_edge("writer", "reviewer")
        graph.add_conditional_edges("reviewer", self.route, {"revise": "writer", "approved": END, "max_rounds": END})
        return graph.compile()

    def stream(self, task: str, max_rounds: int = 3) -> Iterator[tuple[str, dict]]:
        """Yield (agent name, what it changed) after every turn, for a live UI."""
        if max_rounds < 1:
            raise ValueError("max_rounds must be at least 1")
        start = {"task": task, "max_rounds": max_rounds, "round": 0, "drafts": []}
        config = {"recursion_limit": 5 + 2 * max_rounds}
        for update in self.build_graph().stream(start, config, stream_mode="updates"):
            for node, changes in update.items():
                yield node, changes

    def run(self, task: str, max_rounds: int = 3) -> tuple[dict, list[tuple[str, dict]]]:
        """Run to the end. Returns (final state, list of turns)."""
        state: dict = {"task": task, "max_rounds": max_rounds, "drafts": []}
        turns = []
        for node, changes in self.stream(task, max_rounds):
            turns.append((node, changes))
            for key, value in changes.items():
                state[key] = state.get(key, []) + value if key == "drafts" else value
        return state, turns
