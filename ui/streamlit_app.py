"""Milestone 1 status page. Run from the project root with python -m streamlit."""

import httpx
import streamlit as st
from pydantic import ValidationError

from app.config import get_settings
from app.schemas import Health

settings = get_settings()
st.set_page_config(page_title=settings.app_name)
st.title(settings.app_name)
st.write("A project to answer technical questions about the TrueAlarm datasheet "
         "with citations to the original pages.")

st.subheader("System status")
st.button("Refresh status")
try:
    response = httpx.get(f"{settings.backend_url}/health", timeout=12, trust_env=False)
    if response.status_code in (200, 503):
        health = Health.model_validate_json(response.content)
        st.success("Backend available")
        if health.neo4j == "connected":
            st.success("Neo4j connected")
        else:
            st.warning("Neo4j unavailable. Check the database and local settings.")
    else:
        st.error(f"Backend returned HTTP {response.status_code}.")
except httpx.RequestError:
    st.error("Cannot reach the backend. Start FastAPI and refresh the status.")
except ValidationError:
    st.error("Backend returned an unexpected health response.")

st.info("GraphRAG search and question answering are planned for later milestones.")
