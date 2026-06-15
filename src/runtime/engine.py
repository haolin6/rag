from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from src.agents.generators import LocalModelAnswerGenerator, TemplateAnswerGenerator
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, load_domain_specs
from src.runtime.claim_grounding import audit_claim_grounding
from src.runtime.domain_registry import DomainRegistry
from src.runtime.fallback import FallbackAgent
from src.runtime.retrieval_repair import GroundingConfig, RetrievalRepairConfig
from src.runtime.router import DomainRouter
from src.runtime.types import AgentRequest, AgentResponse, RouterDecision
from src.rag.embeddings import build_embedder
from src.rag.reranker import build_reranker


class RoutedAgentEngine:
    def __init__(
        self,
        registry: DomainRegistry,
        router: DomainRouter,
        fallback_agent: FallbackAgent,
        router_confidence_threshold: float = 0.48,
        query_expansion_mode: str = "adaptive",
        query_rewrite_backend: str = "rules",
        retrieval_repair_config: RetrievalRepairConfig | None = None,
        grounding_config: GroundingConfig | None = None,
    ) -> None:
        self.registry = registry
        self.router = router
        self.fallback_agent = fallback_agent
        self.router_confidence_threshold = router_confidence_threshold
        self.query_expansion_mode = query_expansion_mode
        self.query_rewrite_backend = query_rewrite_backend
        self.retrieval_repair_config = retrieval_repair_config or RetrievalRepairConfig()
        self.grounding_config = grounding_config or GroundingConfig()

    @classmethod
    def from_defaults(
        cls,
        *,
        domain_config_dir: Path | None = None,
        embedding_backend: str = "auto",
        retrieval_variant: str | None = None,
        sentence_transformer_model: str | None = None,
        dense_index_backend: str = "none",
        router_backend: str = "keyword_tfidf",
        router_embedding_backend: str | None = None,
        router_sentence_transformer_model: str | None = None,
        response_mode: str = "template",
        agent_backend: str = "native",
        model_path: Path | None = None,
        local_model_max_new_tokens: int = 192,
        cpu_only: bool = False,
        router_confidence_threshold: float = 0.48,
        query_expansion_mode: str = "adaptive",
        query_rewrite_backend: str = "rules",
        knowledge_variant: str = "v1",
        rerank_backend: str = "none",
        cross_encoder_model: Path | None = None,
        cross_encoder_batch_size: int = 8,
        cross_encoder_top_n: int = 10,
        cross_encoder_fusion_weight: float = 0.6,
        retrieval_repair_config: RetrievalRepairConfig | None = None,
        grounding_config: GroundingConfig | None = None,
    ) -> "RoutedAgentEngine":
        specs = load_domain_specs(
            domain_config_dir or DEFAULT_DOMAIN_CONFIG_DIR,
            knowledge_variant=knowledge_variant,
        )

        def embedder_builder():
            return build_embedder(
                backend=embedding_backend,
                sentence_transformer_model=sentence_transformer_model,
            )

        def router_embedder_builder():
            return build_embedder(
                backend=router_embedding_backend or embedding_backend,
                sentence_transformer_model=router_sentence_transformer_model
                or sentence_transformer_model,
            )

        def reranker_builder():
            return build_reranker(
                backend=rerank_backend,
                cross_encoder_model=cross_encoder_model,
                cross_encoder_batch_size=cross_encoder_batch_size,
                cross_encoder_top_n=cross_encoder_top_n,
                cross_encoder_fusion_weight=cross_encoder_fusion_weight,
                cpu_only=cpu_only,
            )

        if response_mode == "local-model":
            if model_path is None:
                raise ValueError("local-model response mode requires --model-path")
            answer_generator = LocalModelAnswerGenerator(
                model_path=model_path,
                max_new_tokens=local_model_max_new_tokens,
                cpu_only=cpu_only,
            )
        else:
            answer_generator = TemplateAnswerGenerator()

        registry = DomainRegistry(
            specs=specs,
            embedder_builder=embedder_builder,
            reranker_builder=reranker_builder,
            answer_generator=answer_generator,
            agent_backend=agent_backend,
            query_expansion_mode=query_expansion_mode,
            query_rewrite_backend=query_rewrite_backend,
            retrieval_repair_config=retrieval_repair_config or RetrievalRepairConfig(),
            dense_index_backend=dense_index_backend,
            retrieval_variant=retrieval_variant,
        )
        router = DomainRouter(
            specs=specs,
            embedder_builder=router_embedder_builder,
            query_expansion_mode=query_expansion_mode,
            router_backend=router_backend,
        )
        fallback = FallbackAgent(
            domain_labels={spec.domain_id: spec.display_name for spec in registry.list_domains()}
        )
        return cls(
            registry=registry,
            router=router,
            fallback_agent=fallback,
            router_confidence_threshold=router_confidence_threshold,
            query_expansion_mode=query_expansion_mode,
            query_rewrite_backend=query_rewrite_backend,
            retrieval_repair_config=retrieval_repair_config or RetrievalRepairConfig(),
            grounding_config=grounding_config or GroundingConfig(),
        )

    def _apply_claim_grounding(self, response: AgentResponse) -> AgentResponse:
        config = self.grounding_config
        if not config.claim_level_enabled or config.mode == "off":
            return response
        if response.needs_clarification:
            return response
        if response.used_tool not in {"retrieve_knowledge", "review_override", "grounding_refusal"} and not response.citations:
            return response
        retrieved_context = [
            {
                "chunk_id": citation.chunk_id,
                "title": citation.title,
                "source": citation.source,
                "content": citation.snippet,
                "snippet": citation.snippet,
            }
            for citation in response.citations
        ]
        result = audit_claim_grounding(
            answer=response.answer,
            retrieved_context=retrieved_context,
            mode=config.mode,
            verifier_backend=config.claim_verifier_backend,
            repair_backend=config.claim_repair_backend,
        )
        trace = (
            *response.debug_trace,
            {
                "stage": "claim_grounding",
                "mode": config.mode,
                "result": result.to_dict(),
            },
        )
        citations = () if result.strict_refusal else response.citations
        return replace(
            response,
            answer=result.final_answer,
            citations=citations,
            debug_trace=trace,
            final_task_success=response.final_task_success and not result.strict_refusal,
        )

    def route(self, request: AgentRequest) -> RouterDecision:
        return self.router.route(request.query, request.dialog_history)

    def run(
        self,
        request: AgentRequest,
        *,
        mode: str = "routed",
        direct_domain: str | None = None,
    ) -> tuple[RouterDecision, AgentResponse]:
        if mode == "direct":
            if not direct_domain:
                raise ValueError("direct mode requires --domain")
            router_decision = RouterDecision(
                domain=direct_domain,
                confidence=1.0,
                reason="direct domain override",
                top2_domains=(direct_domain,),
                raw_scores={direct_domain: 1.0},
            )
            response = self.registry.get_agent(direct_domain).handle(request, router_decision)
            return router_decision, self._apply_claim_grounding(response)

        router_decision = self.route(request)
        if not router_decision.domain or router_decision.confidence < self.router_confidence_threshold:
            return router_decision, self.fallback_agent.respond(request, router_decision)

        agent = self.registry.get_agent(router_decision.domain)
        response = agent.handle(request, router_decision)
        if response.needs_clarification:
            return router_decision, response
        if response.citations or response.used_tool in {
            "handoff_human_support",
            "query_application_status",
            "query_loan_servicer_status",
        }:
            return router_decision, self._apply_claim_grounding(response)
        return router_decision, self.fallback_agent.respond(request, router_decision)

    def run_with_review(
        self,
        request: AgentRequest,
        *,
        mode: str = "routed",
        direct_domain: str | None = None,
    ):
        from src.review.multiagent_review import MultiAgentReviewLoop

        router_decision, draft_response = self.run(
            request,
            mode=mode,
            direct_domain=direct_domain,
        )
        result = MultiAgentReviewLoop(
            router_confidence_threshold=self.router_confidence_threshold
        ).review(request, router_decision, draft_response)
        return replace(result, final_response=self._apply_claim_grounding(result.final_response))

    def run_graph(
        self,
        request: AgentRequest,
        *,
        mode: str = "routed",
        direct_domain: str | None = None,
    ) -> tuple[RouterDecision, AgentResponse]:
        from src.runtime.langgraph_flow import run_graph

        state = run_graph(
            self,
            request,
            mode=mode,
            direct_domain=direct_domain,
            review_loop=False,
        )
        return state["router_decision"], self._apply_claim_grounding(state["final_response"])

    def run_with_review_graph(
        self,
        request: AgentRequest,
        *,
        mode: str = "routed",
        direct_domain: str | None = None,
    ):
        from src.runtime.langgraph_flow import run_graph

        state = run_graph(
            self,
            request,
            mode=mode,
            direct_domain=direct_domain,
            review_loop=True,
        )
        review_result = state["review_result"]
        final_response = self._apply_claim_grounding(state["final_response"])
        return replace(
            review_result,
            draft_response=replace(
                review_result.draft_response,
                debug_trace=tuple(state.get("trace", [])),
            ),
            final_response=final_response,
        )
