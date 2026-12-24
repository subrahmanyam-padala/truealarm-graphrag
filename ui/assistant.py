"""Chat history, evidence cards and answer-specific paths."""

from html import escape
import re

import streamlit as st

from ui.api_client import ApiError, message
from ui.graph_view import paths, steps
from ui.sources import show_page
from ui.state import MODES, QUESTIONS, queue, submit


STATUSES = {
    "answered": ("Validated", "good"),
    "ambiguous": ("Ambiguous", "warn"),
    "conflict": ("Conflicting evidence", "warn"),
    "insufficient_evidence": ("Insufficient evidence", "warn"),
    "generation_failed": ("Generation failed", "bad"),
}


def location(citation):
    parts = [f"Page {citation.page_number}"]
    if citation.table_number:
        parts.append(f"Table {citation.table_number}")
    if citation.row_index:
        parts.append(f"Row {citation.row_index}")
    return " · ".join(parts)


def deduplicate(citations):
    seen = set()
    for citation in citations:
        if citation.evidence_id not in seen:
            seen.add(citation.evidence_id)
            yield citation


def evidence(answer, source, settings, prefix):
    for i, citation in enumerate(deduplicate(answer.citations)):
        key = f"{prefix}-citation-{i}"
        title = f"{location(citation)} · {citation.source_file}"
        card = st.expander(title, key=key, on_change="rerun", icon=":material/description:")
        if not card.open:
            continue
        with card:
            st.text(f"Evidence ID · {citation.evidence_id}\nDocument ID · {citation.document_id}")
            chunk = source.match(citation) if source else None
            if chunk:
                st.caption("Extracted evidence")
                st.text(chunk.text)
            else:
                st.warning("No matching local evidence for this citation.")
            for claim in answer.claims:
                if citation.evidence_id in claim.evidence_ids:
                    st.caption("Supported claim")
                    st.text(claim.text)
                    for condition in claim.qualifications:
                        st.text(condition)
            for path in answer.graph_paths:
                for a, relation, b, fact, refs in steps(path):
                    if citation.evidence_id in refs:
                        st.text(f"{a} → {relation} → {b}\n{fact}")
            if chunk:
                show_page(settings, source.metadata, chunk.page_number)


def diagnostics(answer):
    d = answer.diagnostics
    values = {"Retrieval mode": MODES[answer.retrieval_mode], "Model": d.model if d else None,
              "Validation": answer.validation, "Cited evidence": len({c.evidence_id for c in answer.citations}),
              "Retrieved evidence count": None, "Graph paths": len(answer.graph_paths)}
    for field in ("retrieval_time_ms", "generation_time_ms", "validation_time_ms", "total_time_ms",
                  "input_tokens", "output_tokens", "attempts", "regenerations"):
        value = getattr(d, field, None)
        values[field.replace("_", " ").capitalize()] = value
    with st.expander("Response diagnostics", icon=":material/monitoring:"):
        for name, value in values.items():
            st.text(f"{name}  ·  {value if value is not None else 'Unavailable'}")


def node_labels(client, answer):
    """Use an optional bounded lookup for captions only. Never add its edges to an answer."""
    nodes = {}
    known = st.session_state.setdefault("node_labels", {})
    for path in answer.graph_paths:
        for root in path.nodes[:-1]:
            if root in known:
                nodes.update(known[root])
                continue
            if not re.fullmatch(r"\d{4}-\d{4}(?:-?[A-Z]+)?", root):
                continue
            try:
                graph = client.graph(root, 30, 40)
                known[root] = {n.canonical_id: n for n in graph.nodes}
            except ApiError:
                known[root] = {}
            nodes.update(known[root])
    return nodes


def render_turn(turn, client, settings, source, key):
    with st.chat_message("user", avatar=":material/person:"):
        st.text(turn.question)
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        answer = turn.result
        if turn.error or not answer or answer.status == "generation_failed":
            st.error(turn.error or message(answer.error_code if answer else None))
            if answer:
                diagnostics(answer)
            st.button("Retry", key=f"retry-{key}", on_click=queue,
                      args=(st.session_state, turn.question, turn.mode))
            return
        title, tone = STATUSES[answer.status]
        st.html(f'<div class="answer-head"><strong>TrueAlarm AI</strong><span class="{tone}">{title}</span></div>')
        st.text(answer.answer)
        for warning in answer.warnings:
            if warning.strip(" •.\n") not in answer.answer:
                st.warning(warning)
        if answer.citations:
            chips = "".join(f'<span>{escape(location(c))}</span>' for c in deduplicate(answer.citations))
            st.html(f'<div class="refs">{chips}</div>')
        if answer.graph_paths:
            st.markdown("**Supporting graph relationships**")
        paths(answer.graph_paths, node_labels(client, answer))
        if answer.citations:
            evidence(answer, source, settings, key)
        diagnostics(answer)


def assistant(client, settings, source):
    state = st.session_state
    st.header("Ask your datasheet")
    if not state.history and "pending" not in state:
        st.caption("Each question is answered independently using the selected retrieval mode.")
        st.subheader("Suggested questions")
        for i, question in enumerate(QUESTIONS[:4]):
            st.button(question, key=f"home{i}", on_click=queue, args=(state, question, state.mode),
                      icon=":material/arrow_outward:", width="stretch")
    for i, turn in enumerate(state.history):
        render_turn(turn, client, settings, source, f"chat-{state.chat_id}-{i}")
    if "pending" in state:
        with st.chat_message("user", avatar=":material/person:"):
            st.text(state.pending.question)
        with st.spinner("Checking datasheet evidence and generating an answer…"):
            submit(state, client)
        st.rerun()
    if state.get("notice"):
        st.warning(state.notice)
    question = st.chat_input("Ask a technical question…", max_chars=settings.qa_max_question_length,
                             key=f"input-{state.chat_id}")
    if question is not None:
        queue(state, question, state.mode)
        st.rerun()
