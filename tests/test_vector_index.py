from hashlib import sha256
import json
import os

import numpy as np
import pytest

from app.config import Settings
from app.graph.builder import select_document
from app.ingestion.models import IngestionManifest, Statistics
from app.retrieval.embeddings import normalize, embedding_text, Encoder
from app.retrieval.vector_index import VectorIndex, open_index
from tests.graph_fixtures import chunk


class FakeEncoder:
    dimensions = 3
    identity = {"model": "fixture", "revision": "one", "dimensions": 3}

    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(texts)
        return np.array(
            [[int("red" in t), int("blue" in t), 1] for t in texts], dtype=np.float32
        ) / np.sqrt(np.float32(2))


@pytest.fixture
def index(tmp_path):
    source = IngestionManifest(
        document_id="doc_fixture",
        sha256="a" * 64,
        statistics=Statistics(
            pages=1, tables=0, table_rows=0, narrative_chunks=2, table_row_chunks=0
        ),
        warnings=[],
        artifact_sha256={"chunks.json": "b" * 64},
    )
    return VectorIndex(
        tmp_path, source, [chunk("blue", 2), chunk("red", 1)], FakeEncoder()
    )


def test_embedding_input():
    evidence = chunk("", 3, {"SKU": "4000-1111", "Power": "24 VDC"})
    raw = evidence.text
    assert all(
        s in embedding_text(evidence)
        for s in ["Test chart", "4000-1111", "Power", "24 VDC", "Test"]
    )
    assert evidence.text == raw


def test_normalization():
    assert np.allclose(normalize([[3, 4]], 1, 2), [[0.6, 0.8]])
    for values in ([[1]], [[0, 0]], [[float("nan"), 2]], [[1, float("inf")]]):
        with pytest.raises(ValueError):
            normalize(values, 1, 2)


def test_mapping_reload_and_cosine(index):
    assert index.build()["generated"] == 2
    index.vectors = None
    index.load()
    assert list(index.search("red", 2)) == ["e1", "e2"]
    assert index.search("blue", 1)["e2"] == pytest.approx(1)
    assert index.search("red", 2)["e2"] == pytest.approx(0.5)
    assert index.encoder.calls[0] == ["Test\nred", "Test\nblue"]


def test_reuse_incremental_and_rebuild(index, tmp_path):
    index.build()
    first = index.marker.read_bytes()
    assert index.build()["reused"] == 2
    assert first == index.marker.read_bytes()
    changed = VectorIndex(
        tmp_path,
        index.source,
        [chunk("red changed", 1), chunk("blue", 2)],
        index.encoder,
    )
    with pytest.raises(ValueError, match="Stale"):
        changed.load()
    assert changed.build() == {"indexed": 2, "reused": 1, "generated": 1}
    assert index.encoder.calls[-1] == ["Test\nred changed"]
    assert changed.build(rebuild=True)["generated"] == 2


def test_stale_revision_or_source(index):
    index.build()
    index.source.artifact_sha256["chunks.json"] = "c" * 64
    with pytest.raises(ValueError, match="Stale"):
        index.load()
    index.encoder.identity = {**index.encoder.identity, "revision": "two"}
    with pytest.raises(ValueError, match="Incompatible"):
        index.load()
    assert index.build()["generated"] == 2


@pytest.mark.parametrize(
    "filename", ["embeddings.npy", "evidence_metadata.json", "index_report.json"]
)
def test_corruption(index, filename):
    index.build()
    target = index.folder / index.load().generation / filename
    target.write_bytes(b"broken")
    with pytest.raises(ValueError, match="checksum"):
        index.load()
    assert index.vectors is None
    assert index.build()["generated"] == 2


def test_refuses_pickle_even_with_updated_digest(index):
    index.build()
    path = index.folder / index.load().generation / "embeddings.npy"
    np.save(path, np.array([None], dtype=object))
    manifest = json.loads(index.marker.read_text())
    manifest["vector_hash"] = sha256(path.read_bytes()).hexdigest()
    index.marker.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        index.load()


def test_duplicate_and_failed_publication(index, tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="duplicate"):
        VectorIndex(tmp_path, index.source, [chunk("red"), chunk("red")], index.encoder)
    index.build()
    previous = index.load()
    index.encoder.encode = lambda _: np.array([[1, 0, 0], [1, 0, 0]], dtype=np.float32)
    with pytest.raises(ValueError, match="duplicate"):
        index.build(rebuild=True)
    assert index.load() == previous
    index.encoder = FakeEncoder()

    def fail(*args):
        raise OSError

    monkeypatch.setattr("app.retrieval.vector_index.atomic_write", fail)
    with pytest.raises(OSError):
        index.build(rebuild=True)
    assert index.load() == previous


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_EMBEDDING_TESTS") != "1",
    reason="requires local MiniLM and private index",
)
def test_live_embeddings():
    s = Settings()
    s.require_v2()
    index = open_index(s, select_document(s, None))
    # Read the original generation as a comparison oracle only.
    from app.config import ROOT
    index.folder = ROOT / "data" / "indexes" / index.source.document_id
    index.marker = index.folder / "index_manifest.json"
    marker = index.load()
    assert marker.count == 64 and index.vectors.shape == (64, 384)
    assert index.encoder.model is Encoder(s).model
    assert index.encoder.identity["model"] == s.embedding_model
    assert np.allclose(
        index.encoder.encode(list(index.inputs.values())), index.vectors, atol=1e-5
    )
    assert len(index.search("operating conditions", 5)) == 5


def test_offline_pooling_and_batch_size(monkeypatch):
    class Tokenizer:
        def encode(self, text, **kwargs):
            return text.split()

    class Model:
        tokenizer = Tokenizer()
        max_seq_length = 3

        def get_embedding_dimension(self):
            return 2

        def encode(self, windows, **kwargs):
            assert kwargs["batch_size"] == 2 and kwargs["normalize_embeddings"]
            assert " ".join(" ".join(windows).split()) == "one two three four five six"
            return np.array([[1, 0], [0, 1]])

    monkeypatch.setattr("app.retrieval.embeddings._model", lambda *args: Model())
    enc = Encoder(Settings(embedding_model="test/stub", embedding_batch_size=2))
    assert np.allclose(
        enc.encode(["one two three four five six"]), [[2**-0.5, 2**-0.5]]
    )
