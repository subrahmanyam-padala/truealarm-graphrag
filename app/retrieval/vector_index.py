"""Small exact cosine index. Publish immutable generations with one atomic pointer."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from typing import Literal
from uuid import uuid4

import numpy as np
from pydantic import BaseModel, Field, PositiveInt, TypeAdapter

from app.graph.builder import atomic_write
from app.ingestion.models import Digest, EvidenceChunk, IngestionManifest
from .embeddings import Encoder, embedding_text, normalize


class Record(BaseModel):
    evidence_id: str = Field(min_length=1)
    content_hash: Digest


class Manifest(BaseModel):
    format_version: Literal[1] = 1
    status: Literal["complete"] = "complete"
    document_id: str
    source_hashes: dict[str, Digest]
    encoder: dict
    count: PositiveInt
    generation: str = Field(pattern="^[a-f0-9]{32}$")
    vector_hash: Digest
    metadata_hash: Digest
    report_hash: Digest


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


class VectorIndex:
    def __init__(
        self,
        root: Path,
        source: IngestionManifest,
        chunks: list[EvidenceChunk],
        encoder: Encoder,
    ):
        self.source, self.encoder = source, encoder
        self.folder = root / source.document_id
        self.marker = self.folder / "index_manifest.json"
        self.inputs = {
            c.evidence_id: embedding_text(c)
            for c in sorted(chunks, key=lambda c: c.evidence_id)
        }
        if (
            not chunks
            or len(chunks)
            != source.statistics.narrative_chunks + source.statistics.table_row_chunks
            or len(self.inputs) != len(chunks)
            or any(c.document_id != source.document_id for c in chunks)
        ):
            raise ValueError("Invalid or duplicate evidence")
        self.records = [
            Record(evidence_id=k, content_hash=digest(v.encode()))
            for k, v in self.inputs.items()
        ]
        self.vectors = None

    def _check(self, rows, count):
        if (
            not isinstance(rows, np.ndarray)
            or rows.dtype != np.float32
            or rows.shape != (count, self.encoder.dimensions)
            or not np.isfinite(rows).all()
            or not np.allclose(np.linalg.norm(rows, axis=1), 1, atol=1e-5)
            or len(np.unique(rows, axis=0)) != count
        ):
            raise ValueError("Missing, invalid or duplicate vectors")

    def _read(self, manifest):
        if (
            manifest.document_id != self.source.document_id
            or manifest.encoder != self.encoder.identity
        ):
            raise ValueError("Incompatible index")
        directory = self.folder / manifest.generation

        def checked(name, expected):
            data = (directory / name).read_bytes()
            if digest(data) != expected:
                raise ValueError("Index checksum failed")
            return data

        raw = checked("evidence_metadata.json", manifest.metadata_hash)
        records = TypeAdapter(list[Record]).validate_json(raw)
        if (
            len(records) != manifest.count
            or len({r.evidence_id for r in records}) != manifest.count
        ):
            raise ValueError("Duplicate or missing index records")
        checked("index_report.json", manifest.report_hash)
        buffer = BytesIO(checked("embeddings.npy", manifest.vector_hash))
        rows = np.load(buffer, allow_pickle=False)
        self._check(rows, manifest.count)
        return records, rows

    def load(self) -> Manifest:
        self.vectors = None
        manifest = Manifest.model_validate_json(self.marker.read_bytes())
        records, rows = self._read(manifest)
        if (
            records != self.records
            or manifest.source_hashes != self.source.artifact_sha256
        ):
            raise ValueError("Stale index")
        self.vectors = rows
        return manifest

    def build(self, rebuild=False):
        cache = {}
        previous = None
        if not rebuild and self.marker.exists():
            try:
                previous = Manifest.model_validate_json(self.marker.read_bytes())
                records, rows = self._read(previous)
                cache = {
                    (r.evidence_id, r.content_hash): v
                    for r, v in zip(records, rows, strict=True)
                }
            except (OSError, ValueError, EOFError):
                cache = {}
        keys = [(r.evidence_id, r.content_hash) for r in self.records]
        missing = [k for k in keys if k not in cache]
        if missing:
            new = self.encoder.encode([self.inputs[k[0]] for k in missing])
            cache.update(zip(missing, new, strict=True))
        rows = np.stack([cache[k] for k in keys])
        self._check(rows, len(keys))
        report = {
            "indexed": len(keys),
            "generated": len(missing),
            "reused": len(keys) - len(missing),
        }
        if (
            previous is not None
            and not missing
            and previous.source_hashes == self.source.artifact_sha256
            and records == self.records
        ):
            self.load()
            return report
        generation = uuid4().hex
        directory = self.folder / generation
        directory.mkdir(parents=True)
        buffer = BytesIO()
        np.save(buffer, rows, allow_pickle=False)

        def save(name, data):
            (directory / name).write_bytes(data)
            return digest(data)

        manifest = Manifest(
            document_id=self.source.document_id,
            source_hashes=self.source.artifact_sha256,
            encoder=self.encoder.identity,
            count=len(keys),
            generation=generation,
            vector_hash=save("embeddings.npy", buffer.getvalue()),
            metadata_hash=save(
                "evidence_metadata.json",
                TypeAdapter(list[Record]).dump_json(self.records, indent=2),
            ),
            report_hash=save(
                "index_report.json", json.dumps(report, indent=2).encode()
            ),
        )
        self._read(manifest)
        atomic_write(self.marker, manifest.model_dump_json(indent=2))
        self.load()
        return report

    def search(self, query: str, k: int):
        if self.vectors is None:
            raise RuntimeError("Index not loaded")
        vector = normalize(self.encoder.encode([query]), 1, self.encoder.dimensions)[0]
        return self.search_vector(vector, k)

    def search_vector(self, vector, k):
        if self.vectors is None:
            raise RuntimeError("Index not loaded")
        scores = np.clip(self.vectors @ vector, -1, 1)
        return {
            self.records[i].evidence_id: float(scores[i])
            for i in np.argsort(-scores, kind="stable")[:k]
        }


def open_index(settings, directory):
    from app.extraction.pipeline import load_plan

    marker = (directory / "manifest.json").read_bytes()
    source = IngestionManifest.model_validate_json(marker)
    plan = load_plan(directory)
    if (
        marker != (directory / "manifest.json").read_bytes()
        or source.document_id != plan.document.document_id
    ):
        raise ValueError("Source changed")
    return VectorIndex(
        settings.data_dir / "indexes", source, plan.chunks, Encoder(settings)
    )
