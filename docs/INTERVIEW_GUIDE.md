# Interview guide: Multi-Agent Team

## 30-second summary

> "It's a LangGraph state graph with three nodes: researcher, writer and reviewer. A conditional edge after the reviewer either ends the run (approved, or max rounds reached) or sends it back to the writer. The reviewer's checklist is mostly deterministic code: sections, length, valid citations, every finding cited. The LLM judges only relevance and clarity. Its feedback is stored in the state and injected into the writer's next prompt. The UI streams each node's updates live. Tests run the real graph and prove the loop ends, the max-rounds limit holds, and the feedback reaches the writer."

## Code walk-through

**`team.py`**
- `TeamState` is a `TypedDict`. `drafts` uses an `Annotated[list, operator.add]` reducer, so every draft is kept. The other keys are overwritten by the node that returns them.
- `researcher`: an LLM plans 2–3 queries (JSON) → `search.search()` for each → dedupe by URL, cap at `max_sources` → an LLM writes notes from numbered sources. With no sources, it returns "No sources were found." and doesn't call the LLM.
- `writer`: a fixed-structure prompt with the notes and sources. If there is a failed review in the state, it appends the previous draft and the reviewer's feedback (`WRITER_REVISION`). It increments `round`.
- `reviewer`: `run_checklist` (code) plus a JSON judgement from the LLM, turned into two more `Check`s. Then `passed`, `score` and `feedback_text`, and `status` is set.
- `route` (static, pure): `approved` → END, `round >= max_rounds` → END, otherwise `revise` → writer.
- `build_graph`: `START → researcher → writer → reviewer`, plus `add_conditional_edges("reviewer", route, {...})`.
- `stream`: `graph.stream(..., stream_mode="updates")` yields `{node: changes}` per step. The recursion limit is `5 + 2·max_rounds` as a second safety net.

**`checklist.py`**: each `Check` has `name`, `passed`, `fix` and `must`. The score is passed/total × 10. The pass rule is score ≥ 8 **and** every `must` check passes (sections, valid citations, every finding cited, answers the task).

**`search.py`**: `WebSearch` wraps `ddgs.DDGS().text()` and maps `href/body` to `url/snippet`. Errors return `[]` instead of crashing the run. `DemoSearch` serves fictional sources by query kind.

**`demo.py`**: the demo writer leaves out Risks and citations in round 1 and adds them only when the feedback text mentions them. That way the tests prove the feedback is actually used.

## Likely questions

**Why LangGraph and not a simple while-loop?**
For three nodes a loop would work. The graph makes the control flow explicit and inspectable, gives streaming per node, recursion limits, and an easy path to checkpointing (resume a run), human-in-the-loop interrupts (approve before publishing), and parallel branches (several researchers).

**How do you stop infinite loops?**
In two places: `route` ends at `max_rounds`, and LangGraph's `recursion_limit` is set just above the expected number of steps. A test with a writer that ignores feedback proves the run stops after exactly N rounds.

**Why is the reviewer mostly code?**
LLM judges are inconsistent and tend to approve their own model's text. Structural rules are cheaper and reproducible in code, and their failures turn into precise feedback. The LLM judges only subjective qualities.

**How would you check facts, not only citations?**
Add a fact-checker node: for each sentence with `[n]`, ask an LLM (or an NLI model) whether source *n*'s snippet supports it, and fail the check if it doesn't. Better still, fetch the full page instead of the snippet.

**How would you scale it?**
Fan out several researchers in parallel with LangGraph's `Send`, add a checkpointer (SQLite/Postgres) for long runs, cache searches, and log every turn (LangSmith or OpenTelemetry) to see where drafts fail most often.
