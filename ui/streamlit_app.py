"""TrueAlarm GraphRAG. Run with python -m streamlit run ui/streamlit_app.py."""

import streamlit as st

from app.config import get_settings
from ui.api_client import ApiError, Client
from ui.assistant import assistant
from ui.graph_view import explorer
from ui.sources import source
from ui.state import MODES, QUESTIONS, queue, reset
from ui.styles import BRAND, CSS, DARK
from ui.views import document, lab, overview

VIEWS = ("AI Assistant", "Knowledge Graph", "Retrieval Lab", "Document Explorer", "System Overview")


def sidebar(client, data):
    state = st.session_state
    with st.sidebar:
        st.markdown(BRAND, unsafe_allow_html=True)
        st.button("New chat", icon=":material/add:", type="primary", width="stretch",
                  on_click=reset, args=(state,))
        view = st.radio("Navigation", VIEWS, key="view", label_visibility="collapsed", width="stretch")
        st.divider()
        st.selectbox("Retrieval mode", list(MODES), format_func=MODES.get, key="mode")
        refresh = st.button("Refresh status", icon=":material/refresh:", type="tertiary")
        if refresh or "health" not in state:
            state.health, state.health_error = None, None
            try:
                state.health = client.health()
            except ApiError as exc:
                state.health_error = str(exc)
            state.pop("node_labels", None)
            state.pop("graph_result", None)
        health = state.health
        if not health:
            st.error(state.health_error)
        else:
            status = "Online" if health.qa_ready else "Limited"
            tone = "good" if health.qa_ready else "warn"
            st.html(f'<div class="status-line"><strong>Backend</strong><span class="{tone}">{status}</span></div>')
            if health.neo4j != "connected":
                st.warning("Neo4j unavailable")
            if not health.vector_index_ready or not health.embedding_ready:
                st.warning("Vector retrieval unavailable")
            if not health.gemini_model_confirmed:
                st.warning("Gemini unavailable")
            st.caption("Model")
            st.text(health.gemini_model or "Unavailable")
        if data:
            doc = data.metadata
            st.caption(f"{doc.filename} · Revision {doc.revision or 'unknown'}")
        else:
            st.caption("Local source unavailable")
        with st.expander("Suggested questions", icon=":material/question_answer:"):
            with st.container(key="suggestions"):
                for i, question in enumerate(QUESTIONS):
                    st.button(question, key=f"suggest{i}", width="stretch", type="tertiary",
                              on_click=queue, args=(state, question, state.mode))
    return view


def main():
    st.set_page_config(page_title="TrueAlarm GraphRAG", page_icon=":material/hub:",
                       layout="wide", initial_sidebar_state="auto")
    st.markdown(CSS + (DARK if st.context.theme.type != "light" else ""), unsafe_allow_html=True)
    try:
        settings = get_settings()
    except ValueError:
        st.error("Check the frontend settings in the local environment.")
        return
    state = st.session_state
    if "history" not in state:
        reset(state)
    client = Client(settings)
    data = source(settings)
    view = sidebar(client, data)
    if view == VIEWS[0]:
        assistant(client, settings, data)
    elif view == VIEWS[1]:
        explorer(client, data)
    elif view == VIEWS[2]:
        lab(client, data)
    elif view == VIEWS[3]:
        document(settings, data)
    else:
        overview(settings, data, state.health, state.health_error)


if __name__ == "__main__":
    main()
