"""Draw only the directed facts and paths delivered by FastAPI."""

from html import escape
import math
import re

import plotly.graph_objects as go
import streamlit as st

from ui.api_client import ApiError


COLORS = {
    "Product": "#529afa", "ControlUnit": "#ad8bee", "Protocol": "#f18c53",
    "Specification": "#19b9b8", "Configuration": "#30bf92", "Certification": "#eab44d",
    "Evidence": "#98a2b3", "Fact": "#718096", "Document": "#30466a",
}


def steps(path):
    size = len(path.nodes) - 1
    if any(len(items) != size for items in (path.predicates, path.fact_ids, path.evidence_ids)):
        raise ValueError("Incomplete graph path")
    return [(path.nodes[i], predicate, path.nodes[i + 1], path.fact_ids[i], path.evidence_ids[i])
            for i, predicate in enumerate(path.predicates)]


def label(node):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", node.category).capitalize()


def path_html(path, nodes):
    edges = steps(path)
    parts = []
    for i, key in enumerate(path.nodes):
        node = nodes.get(key)
        name = node.original_values[0] if node and len(key) > 32 and node.original_values else key
        detail = label(node) if node else ""
        if len(key) > 32:
            detail += " · " + key[:12] + "…"
        style = "relay" if node and "Relay" in node.category else "entity"
        parts.append(f'<div class="path-node {style}" title="{escape(key)}">'
                     f'<strong>{escape(name)}</strong><small>{escape(detail)}</small></div>')
        if i < len(edges):
            kind = edges[i][1]
            negative = " negative" if kind == "NOT_COMPATIBLE_WITH" else ""
            parts.append(f'<div class="path-edge{negative}"><span>{escape(kind)}</span></div>')
    return '<div class="path-map">' + "".join(parts) + "</div>"


def paths(items, nodes=None):
    if not items:
        st.caption("No graph paths returned.")
        return
    if any(len(path.nodes) > 2 for path in items):
        st.caption("Each two-hop path shows separate relationships through an intermediate entity.")
    for path in items:
        st.html(path_html(path, nodes or {}))


def filtered(graph, categories, predicates):
    nodes = {n.canonical_id: n for n in graph.nodes if n.entity_type in categories}
    edges = [e for e in graph.edges if e.predicate in predicates
             and e.subject in nodes and e.object in nodes]
    used = {v for e in edges for v in (e.subject, e.object)}
    return {k: v for k, v in nodes.items() if k in used}, edges


def figure(nodes, edges, root):
    """Place the selected product in the center and its neighbors around it."""
    center = root if root in nodes else next(iter(nodes))
    others = [k for k in nodes if k != center]
    points = {center: (0, 0)}
    for i, key in enumerate(others):
        angle = 2 * math.pi * i / len(others)
        points[key] = (math.cos(angle), math.sin(angle))
    fig = go.Figure()
    # Parallel facts share a spoke. Keep their direction, but give the
    # relationship labels a common anchor to avoid overlapping text.
    groups = {}
    for edge in edges:
        groups.setdefault(frozenset((edge.subject, edge.object)), []).append(edge)
    for group in groups.values():
        edge = group[0]
        a, b = points[edge.subject], points[edge.object]
        color = "#ef646c" if edge.predicate == "NOT_COMPATIBLE_WITH" else "#32a99e"
        for fact in group:
            start, end = points[fact.subject], points[fact.object]
            line = "#ef646c" if fact.predicate == "NOT_COMPATIBLE_WITH" else "#32a99e"
            fig.add_annotation(x=end[0], y=end[1], ax=start[0], ay=start[1], xref="x", yref="y",
                               axref="x", ayref="y", text="", arrowhead=3, arrowcolor=line,
                               arrowwidth=2, standoff=16, startstandoff=16)
        labels = list(dict.fromkeys(f.predicate for f in group))
        if len({f.subject for f in group}) > 1:
            labels = list(dict.fromkeys(f"{f.subject_scope} → {f.predicate}" for f in group))
        details = "<br>".join(escape(f"{f.subject_scope} → {f.predicate} → {f.object_label}") for f in group)
        x, y = (a[0]+b[0])*.57, (a[1]+b[1])*.57
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers",
                                 marker=dict(size=9, color=color),
                                 hovertemplate=details + "<extra></extra>", showlegend=False))
        fig.add_annotation(x=x, y=y, text="<br>".join(escape(item) for item in labels), showarrow=False, yshift=18,
                           bgcolor="#102638", borderpad=3, font=dict(size=11, color="#ff9096" if
                           edge.predicate == "NOT_COMPATIBLE_WITH" else "#88e4d9"))
    for kind in sorted({n.entity_type for n in nodes.values()}):
        keys = [key for key, n in nodes.items() if n.entity_type == kind]
        fig.add_trace(go.Scatter(
            x=[points[k][0] for k in keys], y=[points[k][1] for k in keys],
            mode="markers+text", name=kind, customdata=keys,
            text=[escape(k if len(k) <= 24 else nodes[k].category + " " + k[-5:]) for k in keys],
            textposition="bottom center", textfont=dict(size=12),
            marker=dict(size=29, color=COLORS[kind], line=dict(color="#ecf7ff", width=1.4)),
            hovertext=[escape(label(nodes[k]) + " · " + ", ".join(nodes[k].original_values)) for k in keys],
            hovertemplate="%{hovertext}<extra></extra>"))
    fig.update_layout(dragmode="pan", margin=dict(l=5, t=5, r=5, b=5),
                      legend=dict(orientation="h", y=-.03), height=460,
                      xaxis=dict(visible=False, range=[-1.45, 1.45]),
                      yaxis=dict(visible=False, range=[-1.36, 1.36]))
    return fig


def show_fact(edge, source, key):
    title = f"{edge.subject_scope} → {edge.predicate} → {edge.object_label}"
    with st.expander(title, key=key):
        st.text(f"{edge.subject} → {edge.object}")
        if edge.members:
            st.text("Configuration · " + " + ".join(edge.members))
        for name, value in edge.qualifiers.items():
            st.text(f"{name} · {value}")
        for ref in edge.evidence_ids:
            chunk = source.chunks.get(ref) if source else None
            if chunk:
                st.caption(f"Page {chunk.page_number} · {ref}")
                st.text(chunk.text)
            else:
                st.text(ref)


def explorer(client, source):
    st.header("Knowledge Graph")
    st.caption("Explore a product’s immediate neighbors. Red arrows mark explicit incompatibility.")
    state = st.session_state
    with st.form("graph_search"):
        field, left, right = st.columns([2, 1, 1])
        sku = field.text_input("Product SKU", "4098-9791", max_chars=32)
        limit = left.number_input("Node limit", 2, 100, 12)
        count = right.number_input("Edge limit", 1, 100, 12)
        search = st.form_submit_button("Explore", type="primary")
    if search or "graph_result" not in state:
        if not sku.strip():
            st.warning("Enter a product SKU to explore its neighbors.")
            return
        with st.spinner("Loading verified relationships…"):
            try:
                state.graph_result = client.graph(sku.strip(), limit, count)
                state.graph_root = sku.strip().upper()
                state.graph_version = state.get("graph_version", 0) + 1
            except ApiError as exc:
                st.error(str(exc))
                return
    graph = state.graph_result
    if not graph.edges:
        st.info("No verified relationships found. Try another SKU or increase the limits.")
        return
    kinds = sorted({node.entity_type for node in graph.nodes})
    rels = sorted({edge.predicate for edge in graph.edges})
    version = state.graph_version
    a, b, c = st.columns(3)
    categories = a.multiselect("Node types", kinds, placeholder="All node types", key=f"types{version}") or kinds
    subtypes = sorted({node.category for node in graph.nodes if node.entity_type in categories})
    chosen = c.multiselect("Categories", subtypes, placeholder="All categories", key=f"categories{version}")
    predicates = b.multiselect("Relationships", rels, placeholder="All relationships", key=f"rels{version}") or rels
    nodes, edges = filtered(graph, categories, predicates)
    if chosen:
        nodes = {k: v for k, v in nodes.items() if v.category in chosen or k == state.graph_root}
        edges = [f for f in edges if f.subject in nodes and f.object in nodes]
        endpoints = {k for f in edges for k in (f.subject, f.object)}
        nodes = {k: v for k, v in nodes.items() if k in endpoints}
    if not edges:
        st.info("No matching edges. Select both endpoint types and a relationship.")
        return
    st.caption(f"{len(nodes)} nodes · {len(edges)} directed facts · Drag to pan, scroll to zoom, select a node to inspect.")
    if st.button("Reset view", icon=":material/restart_alt:"):
        state.zoom_reset = state.get("zoom_reset", 0) + 1
    event = st.plotly_chart(figure(nodes, edges, state.graph_root),
                            key=f"network{version}-{state.get('zoom_reset', 0)}",
                            on_select="rerun", selection_mode="points",
                            config={"scrollZoom": True, "displaylogo": False})
    selected = next((p.get("customdata") for p in event.selection.points
                     if p.get("customdata") in nodes), None)
    focus = st.selectbox("Inspect node", list(nodes), index=list(nodes).index(selected) if selected else 0,
                         format_func=lambda k: f"{k} · {label(nodes[k])}")
    st.text(" · ".join(nodes[focus].original_values))
    for edge in edges:
        if focus in (edge.subject, edge.object):
            show_fact(edge, source, "graph-" + edge.fact_id)
