from __future__ import annotations

import math
import re
from collections import Counter

from sklearn.metrics.pairwise import cosine_similarity

from src.rag.embeddings import Embedder
from src.rag.knowledge import KnowledgeChunk, load_knowledge_chunks
from src.rag.reranker import NoReranker, Reranker
from src.rag.vector_index import DenseVectorIndex, build_dense_vector_index
from src.runtime.types import DomainSpec, RetrievalHit


TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)?|[\u4e00-\u9fff]", re.IGNORECASE)


def _tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


class Bm25Index:
    def __init__(self, texts: list[str], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_tokens = [_tokenize(text) for text in texts]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]
        self.avg_doc_length = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0.0
        self.term_frequencies = [Counter(tokens) for tokens in self.doc_tokens]
        doc_frequencies: Counter[str] = Counter()
        for frequencies in self.term_frequencies:
            doc_frequencies.update(frequencies.keys())
        total_docs = len(self.doc_tokens)
        self.idf = {
            term: math.log(1.0 + (total_docs - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in doc_frequencies.items()
        }

    def score(self, query: str) -> list[float]:
        query_terms = _tokenize(query)
        if not query_terms or not self.doc_tokens:
            return [0.0 for _ in self.doc_tokens]

        scores: list[float] = []
        for frequencies, doc_length in zip(self.term_frequencies, self.doc_lengths, strict=True):
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                denominator = frequency + self.k1 * (
                    1.0 - self.b + self.b * doc_length / (self.avg_doc_length or 1.0)
                )
                score += self.idf.get(term, 0.0) * (frequency * (self.k1 + 1.0)) / denominator
            scores.append(score)
        return scores


class DomainRetriever:
    def __init__(
        self,
        spec: DomainSpec,
        chunks: list[KnowledgeChunk],
        embedder: Embedder,
        reranker: Reranker | None = None,
        *,
        retrieval_variant: str | None = None,
        dense_index_backend: str = "none",
    ) -> None:
        self.spec = spec
        self.chunks = chunks
        self.embedder = embedder
        self.reranker = reranker or NoReranker()
        self.retrieval_variant = retrieval_variant
        self.dense_index_backend = dense_index_backend
        self._search_texts = [item.search_text for item in chunks]
        self.embedder.fit(self._search_texts)
        self._doc_embeddings = self.embedder.encode(self._search_texts)
        self._bm25_index = (
            Bm25Index(self._search_texts)
            if self.embedder.backend_name == "hybrid" or retrieval_variant == "bm25_only"
            else None
        )
        self._dense_index: DenseVectorIndex | None = build_dense_vector_index(
            dense_index_backend,
            self._doc_embeddings,
        )
        if self._dense_index is not None and not self._dense_index.available:
            self._dense_index = None

    @classmethod
    def from_spec(
        cls,
        spec: DomainSpec,
        embedder: Embedder,
        reranker: Reranker | None = None,
        *,
        retrieval_variant: str | None = None,
        dense_index_backend: str = "none",
    ) -> "DomainRetriever":
        chunks = load_knowledge_chunks(spec.knowledge_source_paths)
        return cls(
            spec=spec,
            chunks=chunks,
            embedder=embedder,
            reranker=reranker,
            retrieval_variant=retrieval_variant,
            dense_index_backend=dense_index_backend,
        )

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievalHit]:
        if self.retrieval_variant == "bm25_only":
            return self._retrieve_bm25_only(query, top_k=top_k)
        if self.embedder.backend_name == "hybrid":
            if self.retrieval_variant == "dense_only":
                return self._retrieve_dense_only(query, top_k=top_k)
            return self._retrieve_hybrid(query, top_k=top_k)

        limit = top_k or self.spec.retrieval_top_k
        indexed_hits = self._rank_dense(query, limit)

        hits = self._hits_from_indexed_scores(
            indexed_hits,
            retrieval_backend=self.embedder.backend_name,
        )
        return self.reranker.rerank(query, hits)

    def _rank_dense(self, query: str, limit: int) -> list[tuple[int, float]]:
        query_embedding = self.embedder.encode([query])
        if self._dense_index is not None:
            return [(item.index, item.score) for item in self._dense_index.search(query_embedding, limit)]
        scores = cosine_similarity(query_embedding, self._doc_embeddings)[0]
        return sorted(enumerate(scores), key=lambda item: item[1], reverse=True)[:limit]

    def _hits_from_indexed_scores(
        self,
        indexed_scores: list[tuple[int, float]],
        *,
        retrieval_backend: str,
        max_score: float | None = None,
        normalize: bool = False,
    ) -> list[RetrievalHit]:
        if max_score is None:
            max_score = max((float(score) for _, score in indexed_scores), default=0.0)
        hits: list[RetrievalHit] = []
        for index, score in indexed_scores:
            normalized_score = (
                float(score / max_score)
                if normalize and max_score and max_score > 0.0
                else float(score)
            )
            chunk = self.chunks[index]
            hits.append(
                RetrievalHit(
                    chunk_id=chunk.chunk_id,
                    domain=chunk.domain,
                    title=chunk.title,
                    source=chunk.source,
                    content=chunk.content,
                    score=normalized_score,
                    raw_score=normalized_score,
                    tags=chunk.tags,
                    retrieval_backend=retrieval_backend,
                    score_components={"retrieval_score": normalized_score},
                )
            )
        return hits

    def _retrieve_dense_only(self, query: str, top_k: int | None = None) -> list[RetrievalHit]:
        limit = top_k or self.spec.retrieval_top_k
        hits = self._hits_from_indexed_scores(
            self._rank_dense(query, limit),
            retrieval_backend="dense_only",
        )
        return self.reranker.rerank(query, hits)

    def _retrieve_bm25_only(self, query: str, top_k: int | None = None) -> list[RetrievalHit]:
        if self._bm25_index is None:
            raise RuntimeError("BM25 retrieval requires a BM25 index.")

        limit = top_k or self.spec.retrieval_top_k
        scores = self._bm25_index.score(query)
        indexed_hits = sorted(
            ((index, score) for index, score in enumerate(scores) if score > 0.0),
            key=lambda item: item[1],
            reverse=True,
        )[:limit]
        hits = self._hits_from_indexed_scores(
            indexed_hits,
            retrieval_backend="bm25_only",
            normalize=True,
        )
        return self.reranker.rerank(query, hits)

    def _retrieve_hybrid(self, query: str, top_k: int | None = None) -> list[RetrievalHit]:
        if self._bm25_index is None:
            raise RuntimeError("Hybrid retrieval requires a BM25 index.")

        limit = top_k or self.spec.retrieval_top_k
        dense_limit = self.spec.dense_candidate_k or limit
        bm25_limit = self.spec.bm25_candidate_k or limit
        rank_constant = self.spec.rrf_rank_constant
        dense_ranked = self._rank_dense(query, dense_limit)
        bm25_scores = self._bm25_index.score(query)
        bm25_ranked = sorted(
            ((index, score) for index, score in enumerate(bm25_scores) if score > 0.0),
            key=lambda item: item[1],
            reverse=True,
        )[:bm25_limit]

        rrf_scores: dict[int, float] = {}
        component_scores: dict[int, dict[str, float]] = {}
        for ranked_hits in (bm25_ranked, dense_ranked):
            for rank, (index, _) in enumerate(ranked_hits, start=1):
                rrf_scores[index] = rrf_scores.get(index, 0.0) + 1.0 / (rank_constant + rank)
                component_scores.setdefault(index, {})
                if ranked_hits is bm25_ranked:
                    component_scores[index]["bm25_rank"] = float(rank)
                else:
                    component_scores[index]["dense_rank"] = float(rank)

        max_rrf_score = 2.0 / (rank_constant + 1.0)
        fused_hits = sorted(
            rrf_scores.items(),
            key=lambda item: (item[1], -item[0]),
            reverse=True,
        )[:limit]

        hits: list[RetrievalHit] = []
        for index, score in fused_hits:
            chunk = self.chunks[index]
            hits.append(
                RetrievalHit(
                    chunk_id=chunk.chunk_id,
                    domain=chunk.domain,
                    title=chunk.title,
                    source=chunk.source,
                    content=chunk.content,
                    score=float(score / max_rrf_score),
                    raw_score=float(score / max_rrf_score),
                    tags=chunk.tags,
                    retrieval_backend="hybrid_rrf",
                    score_components={
                        "rrf_score": float(score),
                        "normalized_retrieval_score": float(score / max_rrf_score),
                        **component_scores.get(index, {}),
                    },
                )
            )
        return self.reranker.rerank(query, hits)
