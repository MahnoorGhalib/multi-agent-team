"""Offline demo LLM: rule-based stand-ins for the three agents, so everything runs with NO API key.

To show the feedback loop, the demo writer's FIRST draft is deliberately sloppy: it forgets the
Risks section and the citations on the key findings. It only fixes what the reviewer's feedback
asks for, so the second draft passes because of the feedback, not by luck.
"""

from __future__ import annotations

import json
import re

RISK_WORDS = ("price", "cost", "rules", "private label", "below")


def extract_topic(task: str) -> str:
    match = re.search(r"\b(?:on|about|for)\s+(.+)", task, re.IGNORECASE)
    topic = match.group(1) if match else task
    return topic.strip().rstrip(".?!") or task


class DemoLLM:
    def complete(self, system: str, user: str) -> str:
        if "plan web searches" in system:
            topic = extract_topic(re.search(r"Task: (.*)", user).group(1))
            return json.dumps({"queries": [f"{topic} market size", f"{topic} competitors",
                                           f"{topic} trends and risks"]})
        if "You are the researcher" in system:
            return self._notes(user)
        if "You are the writer" in system:
            return self._write(user)
        if "You are the reviewer" in system:
            task = re.search(r"Task: (.*)", user).group(1)
            words = [w for w in re.findall(r"[a-z]+", extract_topic(task).lower()) if len(w) > 3]
            draft = user.split("Draft:", 1)[1].lower()
            answers = all(w in draft for w in words)
            return json.dumps({"answers_task": answers, "clear": True,
                               "comments": "Clear and short." if answers else "The brief drifts from the topic."})
        return ""

    @staticmethod
    def _notes(user: str) -> str:
        blocks = re.findall(r"^\[(\d+)\] .*\n(.+)$", user, re.MULTILINE)
        return "\n".join(f"- {snippet.strip()} [{n}]" for n, snippet in blocks)

    @staticmethod
    def _write(user: str) -> str:
        task = re.search(r"Task: (.*)", user).group(1)
        topic = extract_topic(task)
        notes_part = user.split("Research notes:", 1)[1].split("Sources:", 1)[0]
        notes = re.findall(r"^- (.*?) \[(\d+)\]\s*$", notes_part, re.MULTILINE)
        feedback = user.split("Reviewer feedback", 1)[1] if "Reviewer feedback" in user else ""
        add_risks = "Risks" in feedback
        cite = "citation" in feedback.lower()

        risky = [(t, n) for t, n in notes if any(w in t.lower() for w in RISK_WORDS)]
        findings = [(t, n) for t, n in notes if (t, n) not in risky]
        findings += risky[: max(0, 3 - len(findings))]  # at least 3 findings
        lines = [f"# Market brief: {topic}", "", "## Summary"]
        if notes:
            lines.append(f"This brief looks at {topic}. The market is growing, a few companies lead it, and "
                         "online sales grow fastest. Price is the main reason people don't buy.")
        lines += ["", "## Key findings"]
        for text, n in findings[:4]:
            lines.append(f"- {text} [{n}]" if cite else f"- {text}")
        if add_risks:
            lines += ["", "## Risks"]
            for text, n in (risky or notes)[:3]:
                lines.append(f"- {text} [{n}]")
        lines += ["", "## Recommendation",
                  f"Enter {topic} with a focused, mid-priced range and sell online first, where growth is "
                  "fastest. Watch costs from new rules and test demand before scaling up."]
        return "\n".join(lines)
