# Client guide: Multi-Agent Team

## 30-second pitch

> "Instead of one AI answer you can't check, you get a small team: a researcher who finds sources, a writer who drafts, and a reviewer who checks the draft against your checklist and sends it back until it's right. You see every step and every source, and you get a finished brief in minutes instead of days."

## Who it is for

- **Founders and sales teams:** quick market or competitor briefs before a meeting
- **Consultants and agencies:** first drafts of research summaries that follow a house format
- **Marketing:** topic research and draft articles that must cite sources
- Any repeated "research → write → check" task with a clear quality checklist

## Questions clients ask

**"How is this better than asking an AI chat tool directly?"**
Each step is separate and checked. The reviewer uses a checklist (required sections, every finding cited, length), so a draft with missing parts doesn't get through. You can see each source and each version.

**"Can it use our checklist and our format?"**
Yes. The checklist and the brief structure are plain code and text, so I adapt them to your template: sections, tone, length, must-have points.

**"Where do the sources come from?"**
From a free web search by default. It can also use your own documents, a news feed or a paid search API instead.

**"Can it get stuck in a loop?"**
No. There is a maximum number of review rounds. If the draft still doesn't pass, you get the last draft plus a list of what's still missing.

**"Are the facts guaranteed to be right?"**
No. Every fact is tied to a numbered source so you can check it quickly, and the reviewer rejects citations that don't exist. It does not yet verify that each source really says what the sentence claims; a fact-checking agent can be added for that.

**"What does it cost to run?"**
With Gemini's free tier or a local model (Ollama): nothing for demos. In production, a brief costs a few cents of API usage.

## Demo script (2 minutes)

1. Show the three agents in the sidebar and the max-rounds slider (3).
2. Task: "Write a short market brief on plant-based snacks in Germany". Click **Run the team**.
3. **Researcher:** point at the 3 searches and the 6 numbered sources (in demo mode these are fictional).
4. **Writer, round 1:** open the draft. "It forgot the Risks section and the citations."
5. **Reviewer, round 1:** score 6.2/10, the ❌ rows, and the feedback with one fix per problem.
6. **Writer, round 2 → Reviewer:** 10/10, approved. Show the final brief and the download button.
7. Set max rounds to 1 and run again: "it stops after one round and tells you what's still open".
