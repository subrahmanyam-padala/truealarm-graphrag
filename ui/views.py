"""Read-only retrieval comparison, source browser and system overview."""

from statistics import mean, median
from math import ceil

import streamlit as st
import plotly.graph_objects as go

from ui.api_client import ApiError, message
from ui.assistant import location
from ui.graph_view import paths, show_fact
from ui.sources import benchmark, reports, show_page
from ui.state import MODES, QUESTIONS


def lab(client, source):
    st.header("Retrieval Lab")
    st.caption("Compare the same question across four retrieval modes. This view uses no Gemini calls.")
    with st.form("comparison"):
        question = st.text_input("Question", QUESTIONS[0], max_chars=1000)
        run = st.form_submit_button("Compare retrieval modes", type="primary")
    if run:
        if not question.strip():
            st.warning("Enter a question to compare retrieval modes.")
            return
        results = {}
        with st.spinner("Comparing retrieval results…"):
            for mode in MODES:
                try:
                    results[mode] = client.retrieve(question.strip(), mode)
                except ApiError as exc:
                    results[mode] = str(exc)
        st.session_state.lab_results = (question.strip(), results)
    if "lab_results" not in st.session_state:
        return
    query, results = st.session_state.lab_results
    st.text(query)
    rows = []
    for mode, result in results.items():
        row = {"Mode": MODES[mode]}
        if isinstance(result, str):
            row["Status"] = "Unavailable"
        else:
            row.update({"Status": result.status.replace("_", " "), "Evidence": len(result.evidence),
                        "Facts": len(result.facts), "Paths": len(result.graph_paths),
                        "Pages": ", ".join(str(p) for p in sorted({e.page_number for e in result.evidence})),
                        "Time (ms)": result.diagnostics.retrieval_time_ms})
        rows.append(row)
    st.dataframe(rows, hide_index=True)
    st.caption("Cosine compares embedding direction. BM25 scores term matches. Graph priority weighs verified relationships. "
               "Weighted RRF combines reciprocal ranks, gives graph ranks double weight and boosts exact SKUs in hybrid mode. "
               "Scores describe retrieval relevance, not confidence.")
    selected = st.radio("Inspect results", list(results), format_func=MODES.get, horizontal=True)
    result = results[selected]
    if isinstance(result, str):
        st.error(result)
        return
    for warning in result.diagnostics.warnings:
        st.warning(warning)
    if not result.evidence:
        st.info("No evidence returned for this question.")
    for i, item in enumerate(result.evidence, 1):
        scores = item.ranking
        with st.expander(f"{i}. {location(item)} · {item.status.replace('_', ' ')} · RRF {scores.score:.5f}"):
            st.text(item.text)
            st.caption(item.evidence_id)
            for name in ("cosine", "bm25", "graph"):
                value = getattr(scores, name)
                if value is not None:
                    st.text(f"{name.upper()} · {value:.4f}   Rank {scores.ranks.get(name, 'Unavailable')}")
            st.text(" · ".join(scores.reasons))
    st.subheader("Verified facts")
    if not result.facts:
        st.caption("No verified facts returned in this mode.")
    for fact in result.facts:
        show_fact(fact, source, f"lab-{selected}-{fact.fact_id}")
    st.subheader("Graph paths")
    paths(result.graph_paths)


def document(settings, source):
    st.header("Document Explorer")
    if not source:
        st.warning("Source metadata unavailable. Check the configured PDF and ingestion files.")
        return
    doc = source.metadata
    st.text(f"{doc.filename} · Revision {doc.revision or 'Unavailable'} · {doc.page_count} pages")
    st.caption(f"{source.manifest.statistics.tables} tables · {len(source.chunks)} evidence records")
    with st.expander("Extraction warnings", icon=":material/warning:"):
        for warning in source.manifest.warnings:
            st.text(f"Page {warning.page_number or '—'} · {warning.message}")
    preview, records = st.tabs(["Original PDF", "Extracted evidence"])
    with preview:
        number = st.selectbox("PDF page", range(1, doc.page_count + 1))
        show_page(settings, doc, number)
    with records:
        query = st.text_input("Search by SKU or keyword").strip().casefold()
        a, b = st.columns(2)
        page = a.selectbox("Filter by page", [None, *range(1, doc.page_count+1)],
                           format_func=lambda p: f"Page {p}" if p else "All pages")
        kind = b.selectbox("Evidence type", ["All", "Narrative", "Table rows"])
        found = [c for c in source.chunks.values() if (not page or c.page_number == page)
                 and (kind == "All" or (kind == "Narrative") == (c.content_type == "narrative"))
                 and query in c.text.casefold()]
        st.caption(f"{len(found)} matching records")
        if not found:
            st.info("No matching evidence. Clear a filter or try a different term.")
        for i, chunk in enumerate(found, 1):
            name = chunk.metadata.get("title") or chunk.section or "Narrative"
            with st.expander(f"{i}. {location(chunk)} · {name}"):
                if chunk.table_number:
                    for header, value in chunk.metadata.get("values", {}).items():
                        st.text(f"{header} · {value}")
                    for note in chunk.metadata.get("notes", []):
                        st.text(note)
                else:
                    st.text(chunk.text)
                st.text(f"{chunk.evidence_id}\n{chunk.document_id}")


def metrics(group, subset):
    if subset != "development":
        return group[subset]
    cases = [row for row in group["cases"] if "dev" in row["tags"]]
    times = sorted(row["ms"] for row in cases)
    result = {"n": len(cases), "median_ms": median(times), "p95_ms": times[ceil(.95*len(times))-1]}
    for key in ("hit", "recall", "precision", "mrr", "paths", "qualified", "unsupported"):
        values = [c[key] for c in cases if key in c]
        if values:
            result[key] = mean(values)
    return result


def evaluation():
    st.subheader("Retrieval benchmark")
    data = benchmark()
    if not data:
        st.info("No saved results. Run python evaluation/evaluate_retrieval.py from the project root.")
        return
    subset = st.radio("Dataset", ["overall", "development", "heldout"], horizontal=True,
                      format_func={"overall":"All cases", "development":"Development", "heldout":"Held-out"}.get)
    try:
        results = {MODES[m]: metrics(group, subset) for m, group in data["modes"].items()}
        k = data["k"]
        rows = []
        for mode, stats in results.items():
            row = {"Mode": mode, "Cases": stats["n"]}
            for field, name in (("hit", f"Hit@{k}"), ("recall", f"Recall@{k}"), ("precision", f"Precision@{k}"),
                                ("paths", "Complete paths"), ("qualified", "Qualifications"), ("unsupported", "Unsupported")):
                row[name] = f"{stats[field]:.2%}" if stats.get(field) is not None else "—"
            for field, name in (("mrr", "MRR"), ("median_ms", "Median (ms)"), ("p95_ms", "p95 (ms)")):
                row[name] = stats.get(field)
            rows.append(row)
        chart = [{"Mode": mode, "Recall (%)": round(s["recall"]*100, 2),
                  "Precision (%)": round(s["precision"]*100, 2)}
                 for mode, s in results.items() if s.get("recall") is not None and s.get("precision") is not None]
    except (KeyError, TypeError, ValueError, IndexError):
        st.warning("Saved evaluation results are incomplete. Check the evaluation artifacts.")
        return
    st.caption("One datasheet · Previously measured retrieval performance. The held-out cases have since been reviewed.")
    st.dataframe(rows, hide_index=True)
    if chart:
        figure = go.Figure()
        for name, color in (("Recall (%)", "#159e96"), ("Precision (%)", "#608ef5")):
            figure.add_bar(name=name, x=[row["Mode"] for row in chart],
                           y=[row[name] for row in chart], marker_color=color)
        figure.update_layout(barmode="group", height=300, yaxis=dict(range=[0, 100], ticksuffix="%"),
                             legend=dict(orientation="h", y=1.15), margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(figure, config={"displayModeBar": False})
    st.caption("Hit, recall, precision and MRR use evidence-bearing cases. Coverage uses only applicable questions. "
               "A dash indicates an unavailable metric. These measurements cover retrieval only.")


def overview(settings, source, health, error):
    st.header("System Overview")
    if error:
        st.error(error)
    if health:
        checks = {"Backend": True, "Neo4j": health.neo4j == "connected", "Verified graph": health.graph_ready,
                  "Source data": health.source_ready, "Vector index": health.vector_index_ready,
                  "Embedding model": health.embedding_ready, "Gemini configured": health.gemini_configured,
                  "Model confirmed": health.gemini_model_confirmed, "QA ready": health.qa_ready}
        st.dataframe([{"Service": name, "Status": "Ready" if ready else "Unavailable"}
                      for name, ready in checks.items()], hide_index=True)
        st.text(f"Model · {health.gemini_model or 'Unavailable'}")
        if health.gemini_last_error:
            st.warning(message(health.gemini_last_error))
    st.subheader("Local build records")
    graph, index = reports(settings, source)
    stats = {"PDF pages": source.metadata.page_count if source else None,
             "Logical tables": source.manifest.statistics.tables if source else None,
             "Evidence chunks": len(source.chunks) if source else None,
             "Embedding dimensions": health.embedding_dimensions if health and health.embedding_dimensions else (index.encoder.get("dimensions") if index else None),
             "Domain entities": graph.entities if graph else None,
             "Verified facts": graph.validated_facts if graph else None,
             "Graph nodes": sum(graph.nodes_by_label.values()) if graph else None,
             "Graph relationships": sum(graph.relationships_by_type.values()) if graph else None}
    for i, (name, value) in enumerate(stats.items()):
        if i % 4 == 0:
            cols = st.columns(4)
        cols[i % 4].metric(name, f"{value:,}" if isinstance(value, int) else "—", border=True)
    if health and health.vector_backend == "neo4j":
        st.caption(f"{health.embedding_model} ? {health.embedded_evidence_count or 0} indexed vectors ? Neo4j")
    elif index:
        st.caption(f"{index.encoder.get('model', 'Unavailable')} · {index.count} indexed vectors")
    evaluation()
