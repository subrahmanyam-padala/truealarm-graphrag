"""Read one small document in a managed read transaction. Never accept user Cypher."""

import json


from pydantic import TypeAdapter
from app.config import Settings
from .connection import Neo4jConnection
from .models import (
    ExtractedEntity,
    ExtractedSpecification,
    ExtractionConflict,
    GraphPlan,
    GraphBuildReport,
    QualifiedFact,
    EvidenceReference,
)
from .schema import TECHNICAL
from .validation import validate_plan

SOURCES = """
MATCH (e:TrueAlarm:Evidence)-[:EXTRACTED_FROM {document_id:$doc}]->(d:TrueAlarm:Document {canonical_id:$doc})
WHERE e.document_id=$doc AND e.evidence_id=e.canonical_id AND d.sha256=$sha
RETURN e.evidence_id AS id,e.text AS text,e.page_number AS page,e.table_number AS tab,
       e.row_index AS row,e.source_file AS filename,d.conflicts_json AS conflicts
ORDER BY id LIMIT $limit
"""
ENTITIES = """
MATCH (n:TrueAlarm)-[:MENTIONED_IN {document_id:$doc}]->(e:TrueAlarm:Evidence {document_id:$doc})
RETURN properties(n) AS node,collect(e.evidence_id) AS mentions
ORDER BY node.canonical_id LIMIT $limit
"""
FACTS = """
MATCH (f:TrueAlarm:Fact {document_id:$doc,validation_status:'verified'})
      -[:EXTRACTED_FROM {document_id:$doc}]->(d:TrueAlarm:Document {canonical_id:$doc})
MATCH (a:TrueAlarm)<-[:HAS_SUBJECT {document_id:$doc}]-(f)-[:HAS_OBJECT {document_id:$doc}]->(b:TrueAlarm)
MATCH (a)-[r {document_id:$doc}]->(b)
WHERE type(r) IN $predicates AND f.predicate=type(r) AND r.fact_id=f.canonical_id
  AND r.validation_status='verified' AND r.qualifiers_json=f.qualifiers_json
  AND f.subject=a.canonical_id AND f.object=b.canonical_id AND r.evidence_ids=f.evidence_ids
MATCH (f)-[s:SUPPORTED_BY {document_id:$doc}]->(e:TrueAlarm:Evidence {document_id:$doc})
RETURN f.canonical_id AS id, a.canonical_id AS subject,b.canonical_id AS object,
       type(r) AS predicate,r.qualifiers_json AS qualifiers,r.evidence_ids AS ids,
       collect([e.evidence_id,s.method]) AS support
ORDER BY id LIMIT $limit
"""


def read_snapshot(tx, source: GraphPlan, report: GraphBuildReport) -> GraphPlan:
    doc = source.document.document_id
    if (
        report.status != "complete"
        or report.failures
        or report.document_id != doc
        or report.evidence_processed != len(source.chunks)
        or not 0 < report.validated_facts <= 5000
        or not 0 < report.entities <= 5000
    ):
        raise ValueError("Graph build incomplete or outside snapshot limits")
    chunks = {c.evidence_id: c for c in source.chunks}
    rows = tx.run(
        SOURCES, doc=doc, sha=source.document.sha256, limit=len(chunks) + 1
    ).data()
    if len(rows) != len(chunks) or {row["id"] for row in rows} != set(chunks):
        raise ValueError("Incomplete graph evidence")
    for row in rows:
        c = chunks[row["id"]]
        if (row["text"], row["page"], row["tab"], row["row"], row["filename"]) != (
            c.text,
            c.page_number,
            c.table_number,
            c.row_index,
            c.source_file,
        ):
            raise ValueError("Graph evidence mismatch")
    plan = GraphPlan(
        document=source.document,
        chunks=source.chunks,
        warnings=source.warnings,
        conflicts=TypeAdapter(list[ExtractionConflict]).validate_json(
            rows[0]["conflicts"]
        ),
    )
    order = {key: i for i, key in enumerate(chunks)}
    for row in tx.run(ENTITIES, doc=doc, limit=report.entities + 1):
        node = row["node"]
        spec = (
            ExtractedSpecification.model_validate(node)
            if node["entity_type"] == "Specification"
            else None
        )
        mentions = sorted(row["mentions"], key=order.__getitem__)
        plan.entities[node["canonical_id"]] = ExtractedEntity(
            **node, evidence_ids=mentions, specification=spec
        )
    for row in tx.run(
        FACTS,
        doc=doc,
        predicates=[p.value for p in TECHNICAL],
        limit=report.validated_facts + 1,
    ):
        support = dict(row["support"])
        if set(support) != set(row["ids"]) or len(row["support"]) != len(support):
            raise ValueError("Invalid fact provenance")
        refs = []
        for key in row["ids"]:
            ref = EvidenceReference.from_chunk(chunks[key])
            refs.append(
                EvidenceReference(**{**ref.model_dump(), "method": support[key]})
            )
        plan.facts[row["id"]] = QualifiedFact(
            canonical_id=row["id"],
            subject=row["subject"],
            predicate=row["predicate"],
            object=row["object"],
            qualifiers=json.loads(row["qualifiers"]),
            references=refs,
        )
    if (
        len(plan.entities) != report.entities
        or len(plan.facts) != report.validated_facts
    ):
        raise ValueError("Stale graph")
    validate_plan(plan)
    return plan


def load_graph(settings: Settings, source: GraphPlan) -> GraphPlan:
    path = (
        settings.data_dir / "graph" / source.document.document_id / "build_report.json"
    )
    report = GraphBuildReport.model_validate_json(path.read_bytes())
    graph = Neo4jConnection(settings)
    try:
        with graph.session() as session:
            return session.execute_read(read_snapshot, source, report)
    finally:
        graph.close()
