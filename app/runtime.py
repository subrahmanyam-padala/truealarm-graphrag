"""Per-process resources and read-only freshness checks for the local corpus."""

from hashlib import sha256
from threading import BoundedSemaphore
from contextlib import contextmanager
from neo4j import Query

from app.extraction.pipeline import load_plan
from app.graph.builder import select_document
from app.graph.models import GraphBuildReport
from app.graph.reader import read_snapshot
from app.ingestion.models import IngestionManifest
from app.retrieval.embeddings import Encoder
from app.retrieval.vector_index import VectorIndex
from app.retrieval.neo4j_vector import Neo4jVectorIndex, NAME
from app.retrieval.graph_retriever import GraphRetriever
from app.retrieval.pipeline import RetrievalEngine
from app.retrieval.models import RetrievalMode as M
from app.qa.generator import Generator
from app.qa.service import AnswerService
from app.qa.models import ServiceError


def fingerprint(files):
    return {p: sha256(p.read_bytes()).digest() for p in files}


def unchanged(stamp):
    try:
        return bool(stamp) and fingerprint(stamp) == stamp
    except OSError:
        return False


# Check the graph build marker and live technical assertion inventory between requests.
INVENTORY = """MATCH (d:TrueAlarm:Document {canonical_id:$doc})<-[:EXTRACTED_FROM]-
(f:TrueAlarm:Fact {document_id:$doc,validation_status:'verified'})
MATCH (a:TrueAlarm)<-[:HAS_SUBJECT]-(f)-[:HAS_OBJECT]->(b:TrueAlarm)
MATCH (a)-[r {document_id:$doc}]->(b)
WHERE r.fact_id=f.canonical_id AND r.validation_status='verified'
 AND f.subject=a.canonical_id AND f.object=b.canonical_id
 AND f.qualifiers_json=r.qualifiers_json AND r.evidence_ids=f.evidence_ids
 AND type(r)=f.predicate
MATCH (f)-[:SUPPORTED_BY]->(e:TrueAlarm:Evidence)-[:EXTRACTED_FROM]->(d)
RETURN f.canonical_id AS id,f.subject AS subject,f.predicate AS predicate,f.object AS object,
 f.qualifiers_json AS conditions,collect(e.evidence_id) AS refs LIMIT $limit"""


class Runtime:
    def __init__(self, settings, connection):
        self.settings = settings
        self.connection = connection
        self.slots = BoundedSemaphore(settings.qa_max_concurrent_requests)
        self.source_stamp = {}
        self.index_stamp = {}
        self.graph_stamp = {}
        self.encoder = None
        self.engine = None
        self.configured = bool(
            settings.gemini_api_key.get_secret_value() and settings.gemini_model.strip()
        )
        self.service = AnswerService(settings, None)

    @contextmanager
    def slot(self):
        if not self.slots.acquire(blocking=False):
            raise ServiceError("capacity_exceeded")
        try:
            yield
        finally:
            self.slots.release()

    def start(self):
        s = self.settings
        try:
            directory = select_document(s, None)
            marker = directory / "manifest.json"
            manifest = IngestionManifest.model_validate_json(marker.read_bytes())
            self.source_stamp = fingerprint(
                [marker]
                + [
                    directory / name
                    for name in (
                        "metadata.json",
                        "chunks.json",
                        "tables.json",
                        "pages.json",
                        "full_text.txt",
                        "extraction_report.json",
                    )
                ]
            )
            source = load_plan(directory)
            self.engine = RetrievalEngine(s, source)
            self.service.engine = self.engine
        except Exception:
            self.source_stamp = {}
            return
        try:
            self.encoder = Encoder(s)
            if s.vector_backend == "neo4j":
                self.engine.index = Neo4jVectorIndex(s, source, self.encoder, self.connection)
            else:
                self._load_legacy(s, source, manifest)
        except Exception:
            self.index_stamp = {}
        try:
            report_path = (
                s.data_dir / "graph" / source.document.document_id / "build_report.json"
            )
            self.graph_stamp = fingerprint([report_path])
            report = GraphBuildReport.model_validate_json(report_path.read_bytes())
            with self.connection.session() as session:
                plan = session.execute_read(read_snapshot, source, report)
            self.engine.graph = GraphRetriever(plan)
            self.doc = source.document.document_id
        except Exception:
            self.graph_stamp = {}
        if self.configured:
            try:
                self.service.generator = Generator(s)
            except ServiceError as exc:
                self.service.generator_error = exc.code
            except Exception:
                self.service.generator_error = "gemini_unavailable"

    def _load_legacy(self, s, source, manifest):
        index = VectorIndex(s.data_dir / "indexes", manifest, source.chunks, self.encoder)
        info = index.load()
        self.index_stamp = fingerprint(
            [index.marker]
            + [
                index.folder / info.generation / name
                for name in (
                    "embeddings.npy",
                    "evidence_metadata.json",
                    "index_report.json",
                )
            ]
        )
        self.engine.index = index

    def vector_count(self):
        if not self.engine or not self.engine.index:
            return None
        if self.settings.vector_backend == "numpy":
            return len(self.engine.index.records) if unchanged(self.index_stamp) else None
        try:
            return len(self.engine.index.inspect())
        except (ValueError, RuntimeError, KeyError, TypeError):
            return None

    def close(self):
        if self.service.generator:
            self.service.generator.close()

    def graph_ready(self):
        if not unchanged(self.graph_stamp):
            return False
        import json

        facts = self.engine.graph.facts
        try:
            with self.connection.session() as session:
                rows = session.run(
                    Query(INVENTORY, timeout=6), doc=self.doc, limit=len(facts) + 1
                ).data()
            if len(rows) != len(facts) or {r["id"] for r in rows} != set(facts):
                return False
            for row in rows:
                f = facts[row["id"]]
                if (
                    row["subject"],
                    row["predicate"],
                    row["object"],
                    json.loads(row["conditions"]),
                    sorted(row["refs"]),
                ) != (
                    f.subject,
                    f.predicate,
                    f.object,
                    f.qualifiers,
                    sorted(f.evidence_ids),
                ):
                    return False
            return True
        except Exception:
            return False

    def check(self, mode):
        if not self.engine or not unchanged(self.source_stamp):
            raise ServiceError("source_unavailable_or_stale")
        if mode in (M.VECTOR, M.HYBRID):
            if self.encoder is None:
                raise ServiceError("embedding_unavailable")
            if not self.vector_count():
                raise ServiceError("index_unavailable_or_stale")
        if mode in (M.GRAPH, M.HYBRID) and not self.graph_ready():
            raise ServiceError("graph_unavailable_or_stale")

    def readiness(self, connected):
        source = unchanged(self.source_stamp)
        count = self.vector_count() if source and (connected or self.settings.vector_backend == "numpy") else None
        index = bool(count)
        graph = connected and source and self.graph_ready()
        client = self.service.generator
        mode = self.settings.retrieval_mode
        retrieval_ready = bool(
            source
            and (mode not in (M.HYBRID, M.GRAPH) or graph)
            and (mode not in (M.HYBRID, M.VECTOR) or index)
        )
        return dict(
            source_ready=source,
            vector_index_ready=index,
            vector_backend=self.settings.vector_backend,
            vector_index_name=NAME if self.settings.vector_backend == "neo4j" else None,
            embedding_model=self.settings.embedding_model,
            embedding_dimensions=self.encoder.dimensions if self.encoder else None,
            embedded_evidence_count=count,
            retrieval_ready=retrieval_ready,
            embedding_ready=self.encoder is not None,
            graph_ready=graph,
            gemini_configured=self.configured,
            gemini_model=client.model if client else None,
            gemini_model_confirmed=client is not None,
            gemini_generation_verified=bool(client and client.verified),
            gemini_last_error=(
                client.last_failure if client else self.service.generator_error
            ),
            qa_ready=bool(retrieval_ready and client and not client.last_failure),
        )
