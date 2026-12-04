"""Streamlit app: watch the researcher, writer and reviewer work on a task, turn by turn.

Run: streamlit run app.py
"""

import streamlit as st

from agent_team.config import Settings
from agent_team.llm import build_llm
from agent_team.search import build_search
from agent_team.team import Team

st.set_page_config(page_title="Multi-Agent Team", page_icon="🤝", layout="wide")
settings = Settings()
AVATARS = {"researcher": "🔎", "writer": "✍️", "reviewer": "🧐"}

with st.sidebar:
    st.header("⚙️ Settings")
    providers = ["gemini", "ollama", "demo"]
    settings.provider = st.selectbox("LLM provider", providers,
                                     index=providers.index(settings.provider) if settings.provider in providers else 0)
    default_search = settings.search_mode()
    settings.search = st.radio("Search", ["web", "demo"], index=0 if default_search == "web" else 1,
                               help="web: real web search with ddgs (free, no key). demo: fictional sources.")
    max_rounds = st.slider("Max review rounds", 1, 5, settings.max_rounds)
    st.markdown("**The team**\n\n🔎 **Researcher** searches and takes notes\n\n✍️ **Writer** drafts the brief\n\n"
                "🧐 **Reviewer** scores it against a checklist and sends it back with feedback")

st.title("🤝 Multi-Agent Team")
st.caption("A researcher, a writer and a reviewer work on one task. The reviewer sends the draft back "
           "until it passes the checklist or the round limit is reached.")

task = st.text_input("Task", "Write a short market brief on plant-based snacks in Germany")
if st.button("Run the team", type="primary") and task.strip():
    team = Team(build_llm(settings), build_search(settings.search, settings.sources_path), settings.max_sources)
    final: dict = {}
    for agent, changes in team.stream(task, max_rounds):
        final.update({k: v for k, v in changes.items() if k != "drafts"})
        with st.chat_message(agent, avatar=AVATARS[agent]):
            if agent == "researcher":
                st.markdown(f"**Researcher** ran {len(changes['queries'])} searches: "
                            + ", ".join(f"`{q}`" for q in changes["queries"]))
                for i, s in enumerate(changes["sources"], start=1):
                    st.markdown(f"[{i}] [{s['title']}]({s['url']})")
                with st.expander("Research notes"):
                    st.markdown(changes["notes"])
            elif agent == "writer":
                label = "first draft" if changes["round"] == 1 else f"revised draft (round {changes['round']})"
                st.markdown(f"**Writer** wrote the {label}, {len(changes['draft'].split())} words.")
                with st.expander("Show draft"):
                    st.markdown(changes["draft"])
            else:
                r = changes["review"]
                verdict = "✅ **Approved**" if r["passed"] else "↩️ **Sent back to the writer**"
                st.markdown(f"**Reviewer**, round {r['round']}: score **{r['score']}/10**. {verdict}")
                st.dataframe([{"check": c["name"], "result": "✅" if c["passed"] else "❌", "fix": c["fix"]
                               if not c["passed"] else ""} for c in r["checks"]], hide_index=True,
                             use_container_width=True)
                if not r["passed"]:
                    st.markdown("**Feedback for the writer:**\n" + r["feedback"])

    if final.get("status") == "approved":
        st.success(f"Approved after {final['round']} round(s).")
    else:
        st.warning(f"Stopped after {final.get('round')} round(s): the max-rounds limit was reached. "
                   "This is the last draft; check the open points above.")
    st.markdown("---")
    st.markdown(final.get("draft", ""))
    st.download_button("Download brief (Markdown)", final.get("draft", ""), "brief.md", "text/markdown")
