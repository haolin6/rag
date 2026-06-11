from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class VectorIndexSearchResult:
    index: int
    score: float


class DenseVectorIndex:
    backend_name = "in_memory"
    available = False
    notes: tuple[str, ...] = ("index_backend=in_memory",)

    def search(self, query_embedding: Any, top_k: int) -> list[VectorIndexSearchResult]:
        raise NotImplementedError


class FaissVectorIndex(DenseVectorIndex):
    backend_name = "faiss"

    def __init__(self, embeddings: Any, *, index_dir: Path | None = None) -> None:
        import numpy as np

        self.index_dir = index_dir
        self.embeddings = np.asarray(embeddings, dtype="float32")
        if len(self.embeddings.shape) != 2:
            raise ValueError("FAISS index requires a 2D dense embedding matrix.")
        import faiss  # type: ignore[import-not-found]

        self._faiss = faiss
        self.index = faiss.IndexFlatIP(self.embeddings.shape[1])
        self.index.add(self.embeddings)
        self.available = True
        self.notes = (
            "index_backend=faiss",
            f"index_size={self.embeddings.shape[0]}",
            f"index_dim={self.embeddings.shape[1]}",
            f"index_dir={index_dir}" if index_dir else "index_dir=memory",
        )

    def search(self, query_embedding: Any, top_k: int) -> list[VectorIndexSearchResult]:
        import numpy as np

        query = np.asarray(query_embedding, dtype="float32")
        if len(query.shape) == 1:
            query = query.reshape(1, -1)
        scores, indices = self.index.search(query, top_k)
        return [
            VectorIndexSearchResult(index=int(index), score=float(score))
            for index, score in zip(indices[0], scores[0], strict=True)
            if int(index) >= 0
        ]


def build_dense_vector_index(
    backend: str,
    embeddings: Any,
    *,
    index_dir: Path | None = None,
) -> DenseVectorIndex | None:
    normalized = backend.strip().lower()
    if normalized in {"", "none", "in-memory", "in_memory"}:
        return None
    if normalized == "faiss":
        try:
            return FaissVectorIndex(embeddings, index_dir=index_dir)
        except Exception as exc:  # noqa: BLE001
            fallback = DenseVectorIndex()
            fallback.notes = (f"index_backend=faiss_unavailable", f"reason={type(exc).__name__}")
            return fallback
    raise ValueError(f"Unsupported dense vector index backend: {backend}")
