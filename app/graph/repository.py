"""Parameterized projection and transactional read-back of one document."""

import json
from collections import Counter, defaultdict

from neo4j import ManagedTransaction

from .connection import Neo4jConnection
from .models import EntityType as E, GraphPlan, RelationshipType as R, stable_id
from .schema import check_signature
from .validation import validate_plan

DDL = (
    "CREATE CONSTRAINT ta_id IF NOT EXISTS FOR (n:TrueAlarm) REQUIRE n.canonical_id IS UNIQUE",
    "CREATE INDEX ta_category IF NOT EXISTS FOR (n:TrueAlarm) ON (n.category)",
    "CREATE INDEX ta_document IF NOT EXISTS FOR (n:TrueAlarm) ON (n.document_id)",
    "CREATE INDEX ta_property IF NOT EXISTS FOR (n:TrueAlarm) ON (n.property_name)",
    "CREATE INDEX ta_predicate IF NOT EXISTS FOR (n:TrueAlarm) ON (n.predicate)",
)
BATCH = 250


def encode(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


class Projection:
    """Translate domain records to flat properties accepted by Neo4j."""

    def __init__(self, plan: GraphPlan) -> None:
        validate_plan(plan)
        doc = plan.document
        self.doc = doc.document_id
        self.nodes: dict[str, dict] = {}
        self.edges: dict[str, dict] = {}
        self.node(
            E.DOCUMENT,
            self.doc,
            {
                "document_id": self.doc,
                "filename": doc.filename,
                "revision": doc.revision,
                "title": doc.title,
                "sha256": doc.sha256,
                "revision_date": doc.revision_date,
                "page_count": doc.page_count,
                "warnings_json": encode([w.model_dump() for w in plan.warnings]),
                "conflicts_json": encode([c.model_dump() for c in plan.conflicts]),
            },
        )
        for chunk in plan.chunks:
            self.node(
                E.EVIDENCE,
                chunk.evidence_id,
                {
                    **chunk.model_dump(exclude={"metadata", "bounding_boxes"}),
                    "metadata_json": encode(chunk.metadata),
                    "boxes_json": encode(chunk.bounding_boxes),
                },
            )
            self.edge(chunk.evidence_id, R.SOURCE, self.doc)
        for key, entity in plan.entities.items():
            props = entity.model_dump(
                exclude={"specification", "evidence_ids", "entity_type"}
            )
            if entity.specification:
                props.update(entity.specification.model_dump())
                props["property_name"] = entity.specification.name
            self.node(entity.entity_type, key, props)
            for ref in entity.evidence_ids:
                self.edge(key, R.MENTION, ref)
        for key, fact in plan.facts.items():
            props = {
                "fact_id": key,
                "document_id": self.doc,
                "predicate": fact.predicate.value,
                "qualifiers_json": encode(fact.qualifiers),
                "validation_status": fact.validation_status,
                "evidence_ids": [ref.evidence_id for ref in fact.references],
                "page_numbers": sorted({ref.page_number for ref in fact.references}),
                "methods": sorted({ref.method for ref in fact.references}),
            }
            self.node(
                E.FACT,
                key,
                {
                    **props,
                    "subject": fact.subject,
                    "object": fact.object,
                    "references_json": encode(
                        [ref.model_dump() for ref in fact.references]
                    ),
                },
            )
            self.edge(fact.subject, fact.predicate, fact.object, props)
            self.edge(key, R.SUBJECT, fact.subject)
            self.edge(key, R.OBJECT, fact.object)
            self.edge(key, R.SOURCE, self.doc)
            for ref in fact.references:
                self.edge(key, R.SUPPORT, ref.evidence_id, {"method": ref.method})

    def node(self, label: E, key: str, props: dict) -> None:
        if key in self.nodes:
            raise ValueError("Duplicate canonical node")
        self.nodes[key] = {"canonical_id": key, "entity_type": label.value, **props}

    def edge(
        self, source: str, kind: R, target: str, props: dict | None = None
    ) -> None:
        check_signature(
            E(self.nodes[source]["entity_type"]),
            kind,
            E(self.nodes[target]["entity_type"]),
        )
        key = stable_id(
            "rel", self.doc, source, kind, target, (props or {}).get("fact_id")
        )
        if key in self.edges:
            raise ValueError("Duplicate relationship")
        self.edges[key] = {
            "source": source,
            "target": target,
            "type": kind.value,
            "id": key,
            "props": {"document_id": self.doc, **(props or {})},
        }

    def counts(self) -> tuple[dict[str, int], dict[str, int]]:
        return (
            dict(Counter(n["entity_type"] for n in self.nodes.values())),
            dict(Counter(r["type"] for r in self.edges.values())),
        )


def _batches(tx: ManagedTransaction, query: str, rows: list[dict]) -> None:
    for offset in range(0, len(rows), BATCH):
        batch = rows[offset : offset + BATCH]
        count = tx.run(query, rows=batch).single(strict=True)["count"]
        if count != len(batch):
            raise RuntimeError("Unexpected number of records written")


def _write(tx: ManagedTransaction, projection: Projection) -> tuple[dict, dict]:
    nodes = defaultdict(list)
    edges = defaultdict(list)
    for node in projection.nodes.values():
        nodes[E(node["entity_type"])].append(node)
    for edge in projection.edges.values():
        edges[R(edge["type"])].append(edge)
    for label, rows in nodes.items():
        _batches(
            tx,
            f"""UNWIND $rows AS row
            MERGE (n:TrueAlarm:{label.value} {{canonical_id:row.canonical_id}})
            SET n += row RETURN count(n) AS count""",
            rows,
        )
    for kind, rows in edges.items():
        _batches(
            tx,
            f"""UNWIND $rows AS row
            MATCH (a:TrueAlarm {{canonical_id:row.source}})
            MATCH (b:TrueAlarm {{canonical_id:row.target}})
            MERGE (a)-[r:{kind.value} {{relationship_id:row.id}}]->(b)
            SET r += row.props RETURN count(r) AS count""",
            rows,
        )
    return verify_projection(tx, projection)


def verify_projection(
    tx: ManagedTransaction, projection: Projection
) -> tuple[dict, dict]:
    """Read the exact identifiers and endpoints before allowing a commit."""
    node_rows = tx.run(
        """UNWIND $ids AS id MATCH (n:TrueAlarm {canonical_id:id})
        RETURN id, labels(n) AS labels, n.entity_type AS kind""",
        ids=list(projection.nodes),
    ).data()
    edge_rows = tx.run(
        """MATCH (a:TrueAlarm)-[r]->(b:TrueAlarm)
        WHERE r.document_id=$doc AND r.relationship_id IS NOT NULL
        RETURN r.relationship_id AS id, type(r) AS kind,
               a.canonical_id AS source, b.canonical_id AS target""",
        doc=projection.doc,
    ).data()
    if len(node_rows) != len(projection.nodes) or any(
        row["kind"] not in row["labels"]
        or projection.nodes[row["id"]]["entity_type"] != row["kind"]
        for row in node_rows
    ):
        raise RuntimeError("Graph node verification failed")
    expected = {
        (e["id"], e["type"], e["source"], e["target"])
        for e in projection.edges.values()
    }
    found = {(e["id"], e["kind"], e["source"], e["target"]) for e in edge_rows}
    if found != expected or len(found) != len(edge_rows):
        raise RuntimeError("Graph relationship verification failed")
    return (
        dict(Counter(n["kind"] for n in node_rows)),
        dict(Counter(r["kind"] for r in edge_rows)),
    )


class GraphRepository:
    def __init__(self, connection: Neo4jConnection):
        self.connection = connection

    def save(self, projection: Projection) -> tuple[dict, dict]:
        with self.connection.session() as session:
            for statement in DDL:
                session.run(statement).consume()
            return session.execute_write(_write, projection)
