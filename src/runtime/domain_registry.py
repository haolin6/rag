from __future__ import annotations

from collections.abc import Callable

from src.agents.base import DomainAgent, StudentaidDomainAgent
from src.agents.langchain_backend import LangChainDomainAgent, LangChainStudentaidDomainAgent
from src.agents.generators import TemplateAnswerGenerator
from src.rag.embeddings import Embedder
from src.rag.reranker import Reranker
from src.rag.retriever import DomainRetriever
from src.runtime.retrieval_repair import RetrievalRepairConfig
from src.runtime.types import DomainSpec


class DomainRegistry:
    def __init__(
        self,
        specs: dict[str, DomainSpec],
        embedder_builder: Callable[[], Embedder],
        reranker_builder: Callable[[], Reranker] | None,
        answer_generator: TemplateAnswerGenerator,
        agent_backend: str = "native",
        query_expansion_mode: str = "adaptive",
        query_rewrite_backend: str = "rules",
        retrieval_repair_config: RetrievalRepairConfig | None = None,
        dense_index_backend: str = "none",
        retrieval_variant: str | None = None,
    ) -> None:
        self._specs = specs
        self._embedder_builder = embedder_builder
        self._reranker_builder = reranker_builder
        self._answer_generator = answer_generator
        self._agent_backend = agent_backend
        self._query_expansion_mode = query_expansion_mode
        self._query_rewrite_backend = query_rewrite_backend
        self._retrieval_repair_config = retrieval_repair_config or RetrievalRepairConfig()
        self._dense_index_backend = dense_index_backend
        self._retrieval_variant = retrieval_variant or None
        self._retrievers: dict[str, DomainRetriever] = {}
        self._agents: dict[str, DomainAgent] = {}

    def list_domains(self) -> list[DomainSpec]:
        return [self._specs[key] for key in sorted(self._specs)]

    def get_spec(self, domain_id: str) -> DomainSpec:
        return self._specs[domain_id]

    def get_retriever(self, domain_id: str) -> DomainRetriever:
        if domain_id not in self._retrievers:
            self._retrievers[domain_id] = DomainRetriever.from_spec(
                self._specs[domain_id],
                embedder=self._embedder_builder(),
                reranker=self._reranker_builder() if self._reranker_builder else None,
                dense_index_backend=self._dense_index_backend,
                retrieval_variant=self._retrieval_variant,
            )
        return self._retrievers[domain_id]

    def get_agent(self, domain_id: str) -> DomainAgent:
        if domain_id not in self._agents:
            spec = self.get_spec(domain_id)
            retriever = self.get_retriever(domain_id)
            if self._agent_backend == "langchain":
                if domain_id == "studentaid":
                    agent = LangChainStudentaidDomainAgent(
                        spec,
                        retriever,
                        self._answer_generator,
                        self._query_expansion_mode,
                        self._query_rewrite_backend,
                        self._retrieval_repair_config,
                    )
                else:
                    agent = LangChainDomainAgent(
                        spec,
                        retriever,
                        self._answer_generator,
                        self._query_expansion_mode,
                        self._query_rewrite_backend,
                        self._retrieval_repair_config,
                    )
            else:
                if domain_id == "studentaid":
                    agent = StudentaidDomainAgent(
                        spec,
                        retriever,
                        self._answer_generator,
                        self._query_expansion_mode,
                        self._query_rewrite_backend,
                        self._retrieval_repair_config,
                    )
                else:
                    agent = DomainAgent(
                        spec,
                        retriever,
                        self._answer_generator,
                        self._query_expansion_mode,
                        self._query_rewrite_backend,
                        self._retrieval_repair_config,
                    )
            self._agents[domain_id] = agent
        return self._agents[domain_id]
