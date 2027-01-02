"""Native vector lookup and verified, document-scoped embedding migration."""
from contextlib import contextmanager
from hashlib import sha256
from time import perf_counter

import numpy as np
from neo4j import Query

from app.graph.connection import CONNECTION_ERRORS, Neo4jConnection
from app.graph.repository import encode
from app.graph.validation import validate_plan
from .embeddings import embedding_text

NAME = "evidence_embedding_vector_v1"
DIMENSIONS = 384
CREATE = """CREATE VECTOR INDEX evidence_embedding_vector_v1 IF NOT EXISTS
FOR (e:Evidence) ON (e.embedding)
OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}"""
SHOW = """SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties,
state, options, populationPercent WHERE name = $name RETURN *"""
SEARCH = """CALL db.index.vector.queryNodes($name, $candidates, $vector) YIELD node, score
RETURN node.evidence_id AS id, node.document_id AS doc, node.canonical_id AS canonical,
node.embedding_input_hash AS fingerprint, node.embedding_revision AS revision,
node.text AS text, node.page_number AS page, node.table_number AS tab,
node.row_index AS row, node.source_file AS filename, score
ORDER BY score DESC, id LIMIT $k"""
READ = """MATCH (e:Evidence)
RETURN properties(e) AS props, e:TrueAlarm AS valid"""
WRITE = """UNWIND $rows AS row
MATCH (e:TrueAlarm:Evidence {canonical_id:row.id, evidence_id:row.id, document_id:$doc})
WHERE e.text = row.text
SET e += row.values RETURN count(e) AS count"""


def check_index(row, online=True):
    if not row:
        raise RuntimeError("Native vector index missing")
    config = row["options"].get("indexConfig", {})
    if (row["type"] != "VECTOR" or row["entityType"] != "NODE"
            or row["labelsOrTypes"] != ["Evidence"] or row["properties"] != ["embedding"]
            or config.get("vector.dimensions") != DIMENSIONS
            or str(config.get("vector.similarity_function")).lower() != "cosine"):
        raise RuntimeError("Incompatible evidence vector index")
    if online and (row["state"] != "ONLINE" or row["populationPercent"] != 100):
        raise RuntimeError("Native vector index is not online")


def checked_vector(value):
    data = np.asarray(value)
    if data.dtype.kind not in "fiu" or data.shape != (DIMENSIONS,):
        raise ValueError("Invalid embedding dimensions or type")
    data = data.astype(np.float32)
    if not np.isfinite(data).all() or not np.isclose(np.linalg.norm(data), 1, atol=1e-5):
        raise ValueError("Invalid embedding values or norm")
    return data


class Neo4jVectorIndex:
    def __init__(self, settings, source, encoder, connection=None):
        self.settings, self.encoder, self.connection = settings, encoder, connection
        self.doc = source.document.document_id
        self.chunks = {c.evidence_id: c for c in source.chunks}
        if (not self.chunks or len(self.chunks) != len(source.chunks)
                or any(not k or c.document_id != self.doc for k, c in self.chunks.items())
                or encoder.dimensions != DIMENSIONS):
            raise ValueError("Invalid evidence inventory or encoder")
        self.inputs = {k: embedding_text(c) for k, c in self.chunks.items()}
        self.hashes = {k: sha256(v.encode()).hexdigest() for k, v in self.inputs.items()}
        self.metadata = {
            "embedding_model": encoder.identity["model"],
            "embedding_revision": encoder.identity["revision"],
            "embedding_dimensions": DIMENSIONS,
            "embedding_input_version": encoder.identity["input_version"],
        }

    @contextmanager
    def session(self):
        connection = self.connection or Neo4jConnection(self.settings)
        try:
            with connection.session() as session:
                yield session
        except CONNECTION_ERRORS as exc:
            raise RuntimeError("Neo4j vector operation failed") from exc
        finally:
            if self.connection is None:
                connection.close()

    def _inventory(self, tx, expected, strict):
        found = {}
        seen = set()
        for row in tx.run(READ):
            props = row["props"]
            key = props.get("evidence_id")
            if (not row["valid"] or key in seen or key not in expected
                    or any(props.get(k) != v for k, v in expected[key].items())):
                raise ValueError("Evidence identity or provenance mismatch")
            seen.add(key)
            metadata = {**self.metadata, "embedding_input_hash": self.hashes[key]}
            if all(props.get(k) == v for k, v in metadata.items()):
                try:
                    vector = checked_vector(props.get("embedding"))
                    if sha256(vector.tobytes()).hexdigest() == props.get("embedding_hash"):
                        found[key] = vector
                except ValueError:
                    pass
        if seen != self.chunks.keys() or (strict and found.keys() != seen):
            raise ValueError("Incomplete evidence or embedding coverage")
        return found

    def _expected(self):
        # Reuse the same serialization as the graph builder, including notes and boxes.
        return {key: {**c.model_dump(exclude={"metadata", "bounding_boxes"}),
                      "canonical_id": key, "metadata_json": encode(c.metadata),
                      "boxes_json": encode(c.bounding_boxes)}
                for key, c in self.chunks.items()}

    def inspect(self):
        with self.session() as session:
            check_index(session.run(SHOW, name=NAME).single())
            return session.execute_read(self._inventory, self._expected(), True)

    def migrate(self, plan, legacy=None, batch=16):
        # Validate the entire source before opening a transaction. Never repair
        # an evidence identifier or rewrite its source properties.
        self.settings.require_v2()
        try:
            return self._migrate(plan, legacy, batch)
        except (ValueError, RuntimeError, KeyError, TypeError, OSError, EOFError) as exc:
            self.last_failure = dict(total=len(self.chunks), migrated=None, reused=None,
                                     regenerated=None, skipped=None, invalid=None, failed=None,
                                     dimensions=DIMENSIONS, index=NAME, ready=False,
                                     error=type(exc).__name__)
            raise

    def _migrate(self, plan, legacy, batch):
        validate_plan(plan)
        if {c.evidence_id: c for c in plan.chunks} != self.chunks or batch < 1:
            raise ValueError("Invalid migration input")
        expected = self._expected()
        start = perf_counter()
        with self.session() as session:
            existing = session.run(SHOW, name=NAME).single()
            if existing:
                check_index(existing, online=False)
                if existing["state"] == "FAILED":
                    raise RuntimeError("Native vector index failed. Inspect it before migration.")
            stored = session.execute_read(self._inventory, expected, False)
            missing = [k for k in self.chunks if k not in stored]
            reused = {}
            if legacy is not None:
                legacy.load()
                if legacy.encoder.identity != self.encoder.identity or legacy.inputs != self.inputs:
                    raise ValueError("Legacy source or model mismatch")
                reused = {r.evidence_id: checked_vector(v)
                          for r, v in zip(legacy.records, legacy.vectors, strict=True)
                          if r.evidence_id in missing}
            generate = [k for k in missing if k not in reused]
            new = self.encoder.encode([self.inputs[k] for k in generate]) if generate else []
            vectors = {**reused, **dict(zip(generate, new, strict=True))}
            rows = []
            for key, value in vectors.items():
                vector = checked_vector(value)
                rows.append({"id": key, "text": self.chunks[key].text, "values": {
                    **self.metadata, "embedding_input_hash": self.hashes[key],
                    "embedding_hash": sha256(vector.tobytes()).hexdigest(),
                    "embedding": vector.tolist()}})

            def write(tx):
                for i in range(0, len(rows), batch):
                    group = rows[i:i+batch]
                    count = tx.run(WRITE, rows=group, doc=self.doc).single(strict=True)["count"]
                    if count != len(group):
                        raise ValueError("Incomplete embedding write")
                self._inventory(tx, expected, True)

            if rows:
                session.execute_write(write)
            migration_ms = (perf_counter() - start) * 1000
            start = perf_counter()
            if not existing:
                session.run(CREATE).consume()
            session.run("CALL db.awaitIndex($name, $seconds)", name=NAME, seconds=120).consume()
            check_index(session.run(SHOW, name=NAME).single())
            index_ms = (perf_counter() - start) * 1000
        verified = self.inspect()
        return dict(total=len(self.chunks), migrated=len(rows), reused=len(reused),
                    regenerated=len(generate), skipped=len(stored), invalid=0, failed=0,
                    dimensions=DIMENSIONS, coverage=len(verified), index=NAME,
                    ready=True, migration_ms=round(migration_ms, 3),
                    index_ms=round(index_ms, 3))

    def search(self, query, k):
        return self.search_vector(self.encoder.encode([query])[0], k)

    def search_vector(self, vector, k):
        vector = checked_vector(vector)
        if not 1 <= k <= 100:
            raise ValueError("Invalid top K")
        with self.session() as session:
            check_index(session.run(SHOW, name=NAME).single())
            # A single HNSW candidate missed a self-match on this corpus.
            # Use the normal retrieval budget even for a smaller output limit.
            candidates = max(k, self.settings.vector_top_k)
            rows = session.run(Query(SEARCH, timeout=10), name=NAME, k=k, candidates=candidates,
                               vector=vector.tolist()).data()
        result = {}
        for row in rows:
            key = row["id"]
            c = self.chunks.get(key)
            if (not c or key in result or row["canonical"] != key or row["doc"] != self.doc
                    or row["fingerprint"] != self.hashes[key]
                    or row["revision"] != self.metadata["embedding_revision"]
                    or (row["text"], row["page"], row["tab"], row["row"], row["filename"])
                    != (c.text, c.page_number, c.table_number, c.row_index, c.source_file)
                    or not 0 <= row["score"] <= 1):
                raise ValueError("Invalid vector search result")
            # Neo4j reports scaled cosine. Keep the existing cosine field in [-1, 1].
            result[key] = 2 * row["score"] - 1
        return result
