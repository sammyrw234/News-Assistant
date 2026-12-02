"""Streamlit interface.   Run with:  python3 -m streamlit run app.py"""
import traceback
from urllib.parse import urlparse

import streamlit as st

import storage
from agent.loop import run_agent
from agent.postprocess import clean_findings

st.set_page_config(page_title="Research Assistant", page_icon="🔎", layout="centered")

CONF_LABEL = {
    "multiple_sources": ("Multiple sources", "green"),
    "single_source": ("Single source", "orange"),
    "sources_conflict": ("Sources conflict", "red"),
}

# ---------- sidebar: history ----------
st.sidebar.header("Past research")
runs = storage.list_runs()
if not runs:
    st.sidebar.caption("Nothing yet.")
for r in runs:
    label = f"{r['question'][:40]}  ·  {r['created_at'][5:16]}"
    if st.sidebar.button(label, key=f"hist_{r['id']}"):
        st.session_state["run_id"] = r["id"]
        st.rerun()

# ---------- main ----------
st.title("Research Assistant")
st.caption("Searches the past 7 days, reads sources, and reports only what it found. "
           "Always check the links before relying on a finding.")

with st.form("ask"):
    question = st.text_input("What do you want to learn about?",
                             placeholder="e.g. What's new with AI agents?")
    submitted = st.form_submit_button("Research")

if submitted and question.strip():
    stats = {}
    with st.status("Researching...", expanded=True) as status:
        def on_step(step, tool, args):
            detail = args.get("query") or args.get("url") or ""
            st.write(f"Step {step + 1}: `{tool}` {detail}")

        try:
            raw, seen = run_agent(question.strip(), on_step=on_step, stats=stats, verbose=False)
        except Exception as e:
            traceback.print_exc()          # full traceback in the terminal
            status.update(label="Failed", state="error")
            st.error(f"Something went wrong: {e}")
            st.exception(e)                # and in the page, with file and line numbers
            st.stop()

        if raw is None:
            status.update(label="Stopped at the step limit", state="error")
            st.warning("The agent used all its steps without writing an answer. Try a narrower question.")
            st.stop()

        cleaned = clean_findings(raw, seen)
        run_id = storage.save_run(question.strip(), cleaned, stats)
        status.update(label=f"Done in {stats['steps']} steps", state="complete", expanded=False)
    st.session_state["run_id"] = run_id

# ---------- show a run ----------
run_id = st.session_state.get("run_id")
if run_id:
    run = storage.load_run(run_id)
    if run:
        result = run["result"]
        feedback = storage.get_feedback(run_id)
        st.subheader(result["question"])
        st.caption(f"Run #{run_id} · {run['created_at']} · {run['steps']} steps · "
                   f"{(run['input_tokens'] or 0) + (run['output_tokens'] or 0):,} tokens")

        if not result["findings"]:
            st.info("No findings. The agent didn't find anything relevant in the past week.")

        for i, f in enumerate(result["findings"]):
            with st.container(border=True):
                text, color = CONF_LABEL.get(f["confidence"], (f["confidence"], "gray"))
                st.markdown(f"**{i + 1}. {f['finding']}**  :{color}-badge[{text}]")
                st.write(f["details"])
                for s in f["sources"]:
                    host = urlparse(s["url"]).netloc.removeprefix("www.")
                    st.markdown(f"- [{s['name']}]({s['url']})  `{host}`")

                c1, c2, _ = st.columns([1, 1, 6])
                if c1.button("👍" if feedback.get(i) != "useful" else "✅", key=f"up_{run_id}_{i}"):
                    storage.save_feedback(run_id, i, "useful")
                    st.rerun()
                if c2.button("👎" if feedback.get(i) != "wrong" else "❌", key=f"down_{run_id}_{i}"):
                    storage.save_feedback(run_id, i, "wrong")
                    st.rerun()

        # export
        md = [f"# {result['question']}\n"]
        for i, f in enumerate(result["findings"], 1):
            md.append(f"## {i}. {f['finding']}  ({f['confidence']})\n\n{f['details']}\n")
            md += [f"- [{s['name']}]({s['url']})" for s in f["sources"]]
            md.append("")
        st.download_button("Download as Markdown", "\n".join(md),
                           file_name=f"research_{run_id}.md", mime="text/markdown")