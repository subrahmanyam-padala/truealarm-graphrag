"""Read only the configured source and its matching local artifacts."""

from dataclasses import dataclass
from hashlib import sha256
import json

import pymupdf
import streamlit as st
from pydantic import TypeAdapter

from app.ingestion.models import DocumentMetadata, EvidenceChunk, IngestionManifest
from app.graph.models import GraphBuildReport
from app.retrieval.vector_index import Manifest


@dataclass
class Source:
    metadata: DocumentMetadata
    manifest: IngestionManifest
    chunks: dict[str, EvidenceChunk]

    def match(self, citation):
        chunk = self.chunks.get(citation.evidence_id)
        if chunk and all(getattr(chunk, k) == v for k, v in citation.model_dump().items()):
            return chunk
        return None


def stamp(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns


@st.cache_data(show_spinner=False, max_entries=3)
def _source(folder, stamps):
    manifest = IngestionManifest.model_validate_json((folder / "manifest.json").read_bytes())
    def checked(name):
        data = (folder / name).read_bytes()
        if sha256(data).hexdigest() != manifest.artifact_sha256[name]:
            raise ValueError("Source mismatch")
        return data

    doc = DocumentMetadata.model_validate_json(checked("metadata.json"))
    chunks = TypeAdapter(list[EvidenceChunk]).validate_json(checked("chunks.json"))
    if (doc.document_id != folder.name or manifest.document_id != folder.name
            or doc.sha256 != manifest.sha256 or doc.page_count != manifest.statistics.pages
            or len({c.evidence_id for c in chunks}) != len(chunks)
            or any(c.document_id != doc.document_id or c.source_file != doc.filename
                   or c.page_number > doc.page_count for c in chunks)):
        raise ValueError("Inconsistent evidence")
    return Source(doc, manifest, {c.evidence_id: c for c in chunks})


def source(settings):
    try:
        root = settings.data_dir / "processed"
        try:
            identifier = "doc_" + sha256(settings.pdf_path.read_bytes()).hexdigest()
            folder = root / identifier
        except OSError:
            # A missing PDF can still have an unambiguous local extraction.
            folders = list(root.glob("doc_*/manifest.json"))
            if len(folders) != 1:
                return None
            folder = folders[0].parent
        files = ("manifest.json", "metadata.json", "chunks.json")
        data = _source(folder, tuple(stamp(folder / f) for f in files))
        if data.metadata.filename != settings.pdf_path.name or folder.name != "doc_" + data.metadata.sha256:
            return None
        return data
    except (OSError, ValueError, KeyError):
        return None


@st.cache_data(show_spinner=False, max_entries=12)
def _page(path, digest, page, version):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("PDF mismatch")
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        if not 1 <= page <= len(pdf):
            raise ValueError("Page unavailable")
        return pdf[page - 1].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).tobytes("png")


def preview(settings, doc, page):
    """Never resolve a path supplied by a citation, search field or URL."""
    path = settings.pdf_path
    if doc.filename != path.name or not 1 <= page <= doc.page_count:
        raise ValueError("Page unavailable")
    return _page(path, doc.sha256, page, stamp(path))


def show_page(settings, doc, page):
    st.caption(f"Original PDF · {doc.filename} · Page {page} of {doc.page_count}")
    try:
        image = preview(settings, doc, page)
    except (OSError, ValueError, RuntimeError):
        st.warning("PDF preview unavailable. Check the configured source file and revision.")
        return
    st.image(image, width="stretch", caption=f"Page {page}")


@st.cache_data(show_spinner=False, max_entries=8)
def _read(path, version):
    return json.loads(path.read_bytes())


def reports(settings, data):
    if not data:
        return None, None
    doc = data.metadata.document_id
    graph, index = None, None
    try:
        path = settings.data_dir / "graph" / doc / "build_report.json"
        report = GraphBuildReport.model_validate(_read(path, stamp(path)))
        if report.document_id == doc and report.status == "complete":
            graph = report
    except (OSError, ValueError):
        pass
    try:
        path = settings.data_dir / "indexes" / doc / "index_manifest.json"
        report = Manifest.model_validate(_read(path, stamp(path)))
        if report.document_id == doc and report.source_hashes == data.manifest.artifact_sha256:
            index = report
    except (OSError, ValueError):
        pass
    return graph, index


def benchmark():
    from app.config import ROOT
    path = ROOT / "evaluation" / "results" / "v2" / "retrieval_results.json"
    try:
        results = _read(path, stamp(path))
        if not isinstance(results["k"], int) or not results["modes"]:
            return None
        return results
    except (OSError, ValueError, KeyError, TypeError):
        return None
