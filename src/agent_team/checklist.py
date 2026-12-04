"""The reviewer's checklist. Objective checks run in code; two judgement checks come from the LLM.

Each check gives pass/fail and, if it fails, a concrete fix the writer can act on.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

SECTIONS = ["Summary", "Key findings", "Risks", "Recommendation"]
PLACEHOLDERS = re.compile(r"\b(TODO|TBD|lorem ipsum|citation needed|\[source\]|xx+)\b", re.IGNORECASE)
CITATION = re.compile(r"\[(\d+)\]")


@dataclass
class Check:
    name: str
    passed: bool
    fix: str = ""
    must: bool = True  # a "must" check has to pass, whatever the score

    def to_dict(self) -> dict:
        return asdict(self)


def section_text(draft: str, title: str) -> str:
    match = re.search(rf"^##\s*{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", draft, re.MULTILINE | re.DOTALL | re.I)
    return match.group(1).strip() if match else ""


def run_checklist(draft: str, n_sources: int, min_words: int = 150, max_words: int = 400) -> list[Check]:
    checks = [Check("Title", bool(re.match(r"^#\s+\S", draft.strip())), "Start with a '# ' title line.", must=False)]

    missing = [s for s in SECTIONS if not re.search(rf"^##\s*{re.escape(s)}\s*$", draft, re.MULTILINE | re.I)]
    checks.append(Check("All sections", not missing,
                        "Add the missing section(s): " + ", ".join(f"'## {s}'" for s in missing) if missing else ""))

    words = len(re.findall(r"\w+", draft))
    checks.append(Check(f"Length {min_words}-{max_words} words", min_words <= words <= max_words,
                        f"The draft has {words} words; make it {min_words}-{max_words} words.", must=False))

    cited = {int(n) for n in CITATION.findall(draft)}
    invalid = sorted(n for n in cited if not 1 <= n <= n_sources)
    needed = min(3, n_sources)
    ok_cites = not invalid and len(cited) >= needed
    fix = (f"Remove citations to sources that don't exist: {invalid}. " if invalid else "") + (
        f"Cite at least {needed} different sources (found {len(cited - set(invalid))})." if len(cited) < needed else "")
    checks.append(Check("Valid citations", ok_cites, fix.strip()))

    bullets = [b for b in re.findall(r"^\s*[-*]\s+(.*)$", section_text(draft, "Key findings"), re.MULTILINE)]
    uncited = [b for b in bullets if not CITATION.search(b)]
    checks.append(Check("Every key finding cited", bool(bullets) and not uncited,
                        f"Add a source citation like [1] to every key finding ({len(uncited)} without one)."
                        if bullets else "Add 3-5 key findings as bullet points, each with a citation."))

    checks.append(Check("No placeholders", not PLACEHOLDERS.search(draft), "Remove placeholder text (TODO, TBD...).",
                        must=False))
    return checks


def score(checks: list[Check]) -> float:
    return round(10 * sum(c.passed for c in checks) / len(checks), 1)


def passed(checks: list[Check], pass_score: float = 8.0) -> bool:
    return score(checks) >= pass_score and all(c.passed for c in checks if c.must)


def feedback_text(checks: list[Check], comments: str = "") -> str:
    lines = [f"- {c.name}: {c.fix}" for c in checks if not c.passed]
    if comments:
        lines.append(f"- Reviewer comment: {comments}")
    return "\n".join(lines) or "- No changes needed."
