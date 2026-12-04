# 🤝 Multi-Agent Team: Researcher, Writer, Reviewer

**Service: AI agent teams that do multi-step knowledge work.** Give the team a task like "write a short market brief on X". A **researcher** searches the web and takes notes with sources, a **writer** drafts the brief, and a **reviewer** scores it against a checklist and sends it back with concrete feedback until it passes. You watch every turn live.

![Demo](assets/demo.gif)

## The business problem

"Can someone pull together a one-page brief on this market by Friday?" Research, writing and checking are usually done by one busy person, so steps get skipped: sources go missing, the risks section gets forgotten, and nobody checks the numbers. A single AI prompt has the same problem: one long answer, no checks. Here each step is a separate agent with one job, and the reviewer won't let a draft through until it meets the checklist.

## What it does

1. **Researcher** plans 2–3 web searches, runs them with the free `ddgs` search (no API key), and writes numbered research notes. Every fact ends with its source number.
2. **Writer** drafts a brief with a fixed structure: Summary, Key findings (each cited), Risks, Recommendation.
3. **Reviewer** scores the draft against an 8-point checklist. Six checks run in code (sections, length, valid citations, every finding cited, title, no placeholders). Two are judged by the LLM (answers the task, clear for a manager).
4. **If it fails**, the reviewer's feedback, one concrete fix per failed check, goes back to the writer with the previous draft.
5. **The loop ends** when the draft passes, or when the **max-rounds limit** is hit. Then you get the last draft and the open points.
6. **The Streamlit UI shows each agent's turn live:** searches, sources, notes, each draft, each checklist with ✅/❌, and the feedback.

## Architecture

```mermaid
flowchart LR
    T([Task]) --> R[🔎 Researcher<br/>plan searches → ddgs → notes with n]
    R --> W[✍️ Writer<br/>draft brief, fixed structure]
    W --> V[🧐 Reviewer<br/>checklist: 6 code checks + 2 LLM checks]
    V -->|passed| E([Approved brief])
    V -->|failed and round less than max| F[Feedback: one fix per failed check]
    F --> W
    V -->|failed and round = max| S([Stopped: last draft + open points])
```

Built as a **LangGraph** `StateGraph`: three nodes, one conditional edge (`route`) after the reviewer, and a shared state (`task`, `sources`, `notes`, `draft`, `round`, `review`, `drafts`, `status`).

![Screenshot](assets/screenshot.png)

| Part | File | What it does |
|---|---|---|
| Team graph | `src/agent_team/team.py` | The three agent nodes, the `route` function, the LangGraph graph, live streaming |
| Checklist | `src/agent_team/checklist.py` | Code checks, score, pass rule, feedback text |
| Prompts | `src/agent_team/prompts.py` | One prompt per agent with a fixed output format |
| Search | `src/agent_team/search.py` | `ddgs` web search (free, no key) and fictional demo sources |
| LLM | `src/agent_team/llm.py` | `complete(system, user)` for Gemini, Ollama or demo |
| Demo LLM | `src/agent_team/demo.py` | Offline agents. The first draft is deliberately sloppy, to show the loop |
| Web app | `app.py` | Live view of every turn, final brief, Markdown download |
| CLI | `src/agent_team/cli.py` | `agent-team "task" --max-rounds 3` |
| Demo sources | `demo_data/sources.json` | 6 fictional sources (example.com links) |

## Setup

Requires Python 3.10+.

```bash
git clone https://github.com/MahnoorGhalib/multi-agent-team.git
cd multi-agent-team
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[ui,dev]"
cp .env.example .env               # Windows: copy .env.example .env
```

Pick **one** LLM in `.env`:

| Option | Cost | Steps |
|---|---|---|
| **Gemini** (default) | Free tier | Get a key at [Google AI Studio](https://aistudio.google.com/apikey) and set `GOOGLE_API_KEY` |
| **Ollama** | Free, runs locally | Install [Ollama](https://ollama.com), run `ollama pull llama3.1:8b`, then set `LLM_PROVIDER=ollama` |
| **Demo** | Free, offline | Set `LLM_PROVIDER=demo` (rule-based agents + fictional sources) |

Search: `SEARCH=web` uses real web search with `ddgs` (free, no key). `SEARCH=demo` uses the fictional sources. `auto` (the default) picks demo sources in demo mode and web search otherwise.

> Gemini's free tier is for demo tasks only, because Google may use free-tier prompts to improve its products. For confidential topics, use **Ollama** with `SEARCH=demo` or your own internal sources.

## Usage

```bash
streamlit run app.py                                                        # watch the team live
agent-team "Write a short market brief on plant-based snacks in Germany" --provider demo
agent-team "Market brief on e-bike rentals in Munich" --search web --max-rounds 2 --out brief.md
```

Example run (demo mode, shortened):

```text
🔎 RESEARCHER: 6 sources from 3 searches
✍️  WRITER: draft 1 (154 words)
🧐 REVIEWER: round 1, score 6.2/10, sent back
   Feedback for the writer:
   - All sections: Add the missing section(s): '## Risks'
   - Valid citations: Cite at least 3 different sources (found 0).
   - Every key finding cited: Add a source citation like [1] to every key finding (3 without one).
✍️  WRITER: draft 2 (244 words)
🧐 REVIEWER: round 2, score 10.0/10, PASSED
Status: approved after 2 round(s)
```

## Tests

```bash
pytest -q          # 15 tests, fully offline
ruff check .
```

The tests run the **real LangGraph graph** with the demo agents and prove that:
- **the loop ends**: researcher → writer → reviewer → writer → reviewer, then *approved* in round 2;
- **the reviewer's feedback reaches the writer**: the exact feedback text from round 1 is in the writer's round-2 prompt, and not in round 1;
- **the max-rounds limit works**: with a writer that ignores feedback, the loop stops after exactly 1, 2 or 4 rounds with status *stopped: max rounds reached*.

Other tests cover the checklist (good draft passes; missing section, invalid citation and uncited finding fail with concrete fixes), the routing function, the fictional demo sources, and the `ddgs` result mapping and error handling (with a fake `ddgs`, so no network is needed).

**Not tested automatically:** the Streamlit UI, live web search and live Gemini/Ollama calls.

## Design decisions

- **One job per agent.** Small, focused prompts with a fixed output format are easier to test and to fix than one giant prompt.
- **The checklist is mostly code.** Structure, length and citations are checked deterministically, so the score is reproducible and the feedback is concrete ("add '## Risks'"). The LLM only judges what code can't: does it answer the task, is it clear.
- **Feedback is part of the state.** The writer gets its previous draft plus one fix per failed check, so it revises instead of starting over.
- **A hard stop.** `max_rounds` is enforced in `route` and in LangGraph's recursion limit. A team that never agrees can't loop forever or burn API quota.
- **Citations are numbered sources.** Every fact in the brief points to a numbered source from the researcher, and the reviewer rejects numbers that don't exist.
- **Live streaming.** `graph.stream(stream_mode="updates")` yields each agent's changes as soon as it finishes, so the UI shows the work as it happens.

## Limitations

- The checklist checks that citations exist and are valid, not that each sentence is really supported by its source. A fact-checking agent would be the next step.
- Free web search can be rate-limited. Then the researcher finds fewer sources, and the reviewer will fail the citation check.
- The demo agents are rule-based and always write the same kind of brief. Real writing needs Gemini or Ollama.
- Each run is independent: there is no memory between tasks, and no human approval step before the final brief.

## License

MIT, © 2026 Mahnoor Ghalib

---

**Work with me:** I build AI agents, chatbots and automations like this one for businesses. See my profile: https://github.com/MahnoorGhalib
