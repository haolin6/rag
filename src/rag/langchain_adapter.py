from __future__ import annotations

from src.rag.retriever import DomainRetriever


def build_langchain_retriever(domain_retriever: DomainRetriever):
    """Wrap the local retriever as a LangChain retriever when langchain is installed."""

    try:
        from langchain_core.documents import Document
        from langchain_core.retrievers import BaseRetriever
    except ImportError as exc:
        raise RuntimeError(
            "LangChain is not installed. Install `langchain-core` to use the adapter."
        ) from exc

    class _RetrieverAdapter(BaseRetriever):
        retriever: DomainRetriever

        def _get_relevant_documents(self, query: str):
            hits = self.retriever.retrieve(query)
            return [
                Document(
                    page_content=hit.content,
                    metadata={
                        "chunk_id": hit.chunk_id,
                        "domain": hit.domain,
                        "title": hit.title,
                        "source": hit.source,
                        "score": hit.score,
                        "raw_score": hit.evidence_score,
                        "retrieval_backend": hit.retrieval_backend,
                        "tags": list(hit.tags),
                    },
                )
                for hit in hits
            ]

    return _RetrieverAdapter(retriever=domain_retriever)
