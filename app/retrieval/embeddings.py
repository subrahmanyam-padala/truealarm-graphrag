"""Local Sentence Transformers encoder with revision-pinned safe weights."""

from functools import lru_cache
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path

import numpy as np

from app.config import Settings
from app.extraction.normalizer import skus
from app.ingestion.models import EvidenceChunk


def embedding_text(chunk: EvidenceChunk) -> str:
    # Row text already preserves the full table title, headers, values and notes.
    products = " ".join(skus(chunk.text))
    return "\n".join(filter(None, [chunk.section, products, chunk.text]))


def normalize(rows, count: int, dimensions: int) -> np.ndarray:
    rows = np.asarray(rows, dtype=np.float32)
    if rows.shape != (count, dimensions) or not np.isfinite(rows).all():
        raise ValueError("Invalid embedding shape or values")
    norms = np.linalg.norm(rows, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms <= 0).any():
        raise ValueError("Invalid vector length")
    return rows / norms


@lru_cache(maxsize=1)
def _model(name: str, revision: str, device: str, cache: Path):
    try:
        from huggingface_hub import snapshot_download
        from sentence_transformers import SentenceTransformer

        files = [
            "model.safetensors",
            "config.json",
            "modules.json",
            "1_Pooling/config.json",
            "config_sentence_transformers.json",
            "sentence_bert_config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "vocab.txt",
            "special_tokens_map.json",
        ]
        path = cache / name.replace("/", "--") / revision
        if any(not (path / f).is_file() for f in files):
            snapshot_download(
                repo_id=name,
                revision=revision,
                local_dir=path,
                allow_patterns=files,
                token=False,
                max_workers=1,
            )
        if path.name != revision or not (path / "model.safetensors").is_file():
            raise ValueError("Invalid snapshot")
        if (
            name == "sentence-transformers/all-MiniLM-L6-v2"
            and revision == "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
        ):
            with (path / "model.safetensors").open("rb") as weights:
                if (
                    file_digest(weights, "sha256").hexdigest()
                    != "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"
                ):
                    raise ValueError("MiniLM weight checksum mismatch")
        return SentenceTransformer(
            str(path),
            device=device,
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
    except Exception as exc:
        raise RuntimeError(
            "Cannot load local encoder. Check network for first download, cache, revision and device."
        ) from exc


class Encoder:
    def __init__(self, settings: Settings):
        self.model = _model(
            settings.embedding_model,
            settings.embedding_revision,
            settings.embedding_device,
            settings.data_dir / "models",
        )
        self.batch = settings.embedding_batch_size
        self.dimensions = self.model.get_embedding_dimension()
        if not self.dimensions or (
            settings.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
            and self.dimensions != 384
        ):
            raise ValueError("Unexpected model dimensions")
        self.identity = {
            "model": settings.embedding_model,
            "revision": settings.embedding_revision,
            "sentence_transformers": version("sentence-transformers"),
            "transformers": version("transformers"),
            "torch": version("torch"),
            "device": settings.embedding_device,
            "dimensions": self.dimensions,
            "window": self.model.max_seq_length,
            "input_version": 1,
        }

    def _windows(self, text):
        # Split only the embedding input. Keep every word even in long sections.
        if (
            len(self.model.tokenizer.encode(text, truncation=False, verbose=False))
            <= self.model.max_seq_length
        ):
            return [text]
        middle = len(text) // 2
        split = text.rfind(" ", 0, middle + 1)
        if split <= 0:
            split = middle
        return self._windows(text[:split]) + self._windows(text[split:])

    def encode(self, texts: list[str]) -> np.ndarray:
        groups = [self._windows(t) for t in texts]
        windows = [w for group in groups for w in group]
        vectors = self.model.encode(
            windows,
            batch_size=self.batch,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        offsets = np.cumsum([0] + [len(g) for g in groups])
        rows = [vectors[a:b].mean(axis=0) for a, b in zip(offsets, offsets[1:])]
        return normalize(rows, len(texts), self.dimensions)
