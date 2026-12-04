"""Command line for the agent team. Prints every agent's turn as it happens.

  agent-team "Write a short market brief on plant-based snacks in Germany" --provider demo
  agent-team "Market brief on e-bike rentals in Munich" --max-rounds 2 --search web
"""

from __future__ import annotations

import argparse
import sys

from .config import Settings
from .llm import build_llm
from .search import build_search
from .team import Team


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Researcher + writer + reviewer agents working on one task")
    p.add_argument("task")
    p.add_argument("--provider", choices=["gemini", "ollama", "demo"], help="Overrides LLM_PROVIDER")
    p.add_argument("--search", choices=["web", "demo", "auto"], help="Overrides SEARCH")
    p.add_argument("--max-rounds", type=int, help="Max writer/reviewer rounds (default 3)")
    p.add_argument("--out", help="Save the final brief to this Markdown file")
    args = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # emoji also print on a Windows console or when piped
        sys.stdout.reconfigure(encoding="utf-8")

    settings = Settings()
    if args.provider:
        settings.provider = args.provider
    if args.search:
        settings.search = args.search
    max_rounds = args.max_rounds or settings.max_rounds
    team = Team(build_llm(settings), build_search(settings.search_mode(), settings.sources_path),
                settings.max_sources)

    final = {}
    for agent, changes in team.stream(args.task, max_rounds):
        final.update({k: v for k, v in changes.items() if k != "drafts"})
        if agent == "researcher":
            print(f"\n🔎 RESEARCHER: {len(changes['sources'])} sources from {len(changes['queries'])} searches")
            for i, s in enumerate(changes["sources"], start=1):
                print(f"   [{i}] {s['title']}  {s['url']}")
        elif agent == "writer":
            words = len(changes["draft"].split())
            print(f"\n✍️  WRITER: draft {changes['round']} ({words} words)")
        elif agent == "reviewer":
            r = changes["review"]
            print(f"\n🧐 REVIEWER: round {r['round']}, score {r['score']}/10, "
                  f"{'PASSED' if r['passed'] else 'sent back'}")
            for c in r["checks"]:
                print(f"   {'✅' if c['passed'] else '❌'} {c['name']}")
            if not r["passed"]:
                print("   Feedback for the writer:\n   " + r["feedback"].replace("\n", "\n   "))

    print(f"\nStatus: {final.get('status')} after {final.get('round')} round(s)\n")
    print(final.get("draft", ""))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(final.get("draft", ""))
        print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()
