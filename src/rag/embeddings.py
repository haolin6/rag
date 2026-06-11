from __future__ import annotations

from pathlib import Path
from typing import Protocol

from sklearn.feature_extraction.text import TfidfVectorizer


class Embedder(Protocol):
    backend_name: str
    notes: tuple[str, ...]

    def fit(self, texts: list[str]) -> None:
        ...

    def encode(self, texts: list[str]):
        ...


class TfidfCharNgramEmbedder:
    backend_name = "tfidf"

    def __init__(self) -> None:
        self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 4))
        self.notes: tuple[str, ...] = ()

    def fit(self, texts: list[str]) -> None:
        self.vectorizer.fit(texts)

    def encode(self, texts: list[str]):
        return self.vectorizer.transform(texts)


class SentenceTransformerEmbedder:
    backend_name = "sentence-transformers"

    def __init__(self, model_name_or_path: str) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name_or_path)
        self.notes: tuple[str, ...] = (f"model={model_name_or_path}",)

    def fit(self, texts: list[str]) -> None:
        _ = texts

    def encode(self, texts: list[str]):
        return self.model.encode(texts, normalize_embeddings=True)


class HybridEmbedder:
    backend_name = "hybrid"

    def __init__(self, dense_embedder: SentenceTransformerEmbedder) -> None:
        self.dense_embedder = dense_embedder
        self.notes: tuple[str, ...] = (
            "sparse=bm25",
            "dense=sentence-transformers",
            "fusion=rrf",
            *dense_embedder.notes,
        )

    def fit(self, texts: list[str]) -> None:
        self.dense_embedder.fit(texts)

    def encode(self, texts: list[str]):
        return self.dense_embedder.encode(texts)


def build_embedder(
    backend: str = "auto",
    sentence_transformer_model: str | None = None,
) -> Embedder:
    normalized = backend.strip().lower()
    if normalized == "tfidf":
        return TfidfCharNgramEmbedder()

    if normalized == "sentence-transformers":
        if not sentence_transformer_model:
            raise ValueError("sentence-transformers backend requires --sentence-transformer-model")
        return SentenceTransformerEmbedder(sentence_transformer_model)

    if normalized == "hybrid":
        if not sentence_transformer_model:
            raise ValueError("hybrid backend requires --sentence-transformer-model")
        return HybridEmbedder(SentenceTransformerEmbedder(sentence_transformer_model))

    if normalized != "auto":
        raise ValueError(f"Unsupported embedding backend: {backend}")

    if sentence_transformer_model:
        model_path = Path(sentence_transformer_model)
        if model_path.exists():
            try:
                return SentenceTransformerEmbedder(str(model_path))
            except Exception as exc:  # noqa: BLE001
                embedder = TfidfCharNgramEmbedder()
                embedder.notes = (f"sentence_transformer_fallback={type(exc).__name__}",)
                return embedder

    embedder = TfidfCharNgramEmbedder()
    embedder.notes = (
        "auto_backend_selected=tfidf",
        "provide a local sentence-transformers model path to enable dense retrieval",
    )
    return embedder
