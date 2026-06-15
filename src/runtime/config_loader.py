from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from src.runtime.types import DomainSpec
from src.runtime.retrieval_repair import GroundingConfig, RetrievalRepairConfig


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOMAIN_CONFIG_DIR = REPO_ROOT / "configs" / "domains"
DEFAULT_RUNTIME_CONFIG_PATH = REPO_ROOT / "configs" / "runtime" / "default.yaml"


@dataclass(frozen=True)
class RuntimeConfig:
    domain_config_dir: Path = DEFAULT_DOMAIN_CONFIG_DIR
    knowledge_variant: str = "v1"
    embedding_backend: str = "hybrid"
    retrieval_variant: str = ""
    sentence_transformer_model: str = str(REPO_ROOT / "models" / "bge-small-zh-v1.5")
    dense_index_backend: str = "none"
    router_backend: str = "keyword_tfidf"
    router_embedding_backend: str = ""
    router_sentence_transformer_model: str = ""
    agent_backend: str = "native"
    response_mode: str = "template"
    model_path: Path = REPO_ROOT / "models" / "Qwen3-4B-Instruct-2507"
    cpu_only: bool = False
    local_model_max_new_tokens: int = 192
    router_confidence_threshold: float = 0.48
    query_expansion_mode: str = "adaptive"
    query_rewrite_backend: str = "rules"
    rerank_backend: str = "cross-encoder"
    cross_encoder_model: Path = REPO_ROOT / "models" / "bge-reranker-base"
    cross_encoder_batch_size: int = 8
    cross_encoder_top_n: int = 10
    cross_encoder_fusion_weight: float = 0.6
    orchestration: str = "classic"
    log_runs: bool = False
    log_dir: Path = REPO_ROOT / "reports" / "runtime_logs"
    retrieval_repair: RetrievalRepairConfig = field(default_factory=RetrievalRepairConfig)
    grounding: GroundingConfig = field(default_factory=GroundingConfig)


def resolve_repo_path(path_text: str, base_dir: Path) -> Path:
    candidate = Path(path_text)
    if candidate.is_absolute():
        return candidate
    repo_path = (REPO_ROOT / candidate).resolve()
    if repo_path.exists():
        return repo_path
    return (base_dir / candidate).resolve()


def _variant_path(domain_id: str, variant: str) -> Path:
    if variant == "semantic_v2_clean":
        return REPO_ROOT / "data" / "knowledge" / domain_id / "chunks_doc2dial_semantic_v2_clean.jsonl"
    return REPO_ROOT / "data" / "knowledge" / domain_id / "chunks_v1.jsonl"


def _resolve_knowledge_paths(
    payload: dict,
    *,
    base_dir: Path,
    domain_id: str,
    knowledge_variant: str,
) -> tuple[tuple[Path, ...], str]:
    if knowledge_variant != "v1":
        variant_path = _variant_path(domain_id, knowledge_variant)
        if variant_path.exists():
            return (variant_path,), knowledge_variant
    return tuple(
        resolve_repo_path(item, base_dir) for item in payload.get("knowledge_source_paths", [])
    ), "v1"


def _load_mode_text(value: object, default: str = "off") -> str:
    if value is None:
        return default
    if value is False:
        return "off"
    if value is True:
        return "audit_only"
    return str(value)


def load_domain_spec(path: Path, *, knowledge_variant: str = "v1") -> DomainSpec:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    domain_id = str(payload["domain_id"])
    knowledge_paths, actual_knowledge_variant = _resolve_knowledge_paths(
        payload,
        base_dir=path.parent,
        domain_id=domain_id,
        knowledge_variant=knowledge_variant,
    )
    return DomainSpec(
        domain_id=domain_id,
        display_name=str(payload["display_name"]),
        description=str(payload["description"]),
        knowledge_source_paths=knowledge_paths,
        retrieval_top_k=int(payload.get("retrieval_top_k", 20)),
        clarification_policy=str(payload.get("clarification_policy", "")),
        allowed_tools=tuple(str(item) for item in payload.get("allowed_tools", [])),
        system_prompt_template=str(payload.get("system_prompt_template", "")),
        min_retrieval_score=float(payload.get("min_retrieval_score", 0.18)),
        routing_keywords=tuple(str(item) for item in payload.get("routing_keywords", [])),
        routing_examples=tuple(str(item) for item in payload.get("routing_examples", [])),
        domain_boundary_hints=tuple(str(item) for item in payload.get("domain_boundary_hints", [])),
        knowledge_variant=actual_knowledge_variant,
        bm25_candidate_k=(
            int(payload["bm25_candidate_k"]) if payload.get("bm25_candidate_k") is not None else None
        ),
        dense_candidate_k=(
            int(payload["dense_candidate_k"]) if payload.get("dense_candidate_k") is not None else None
        ),
        rrf_rank_constant=int(payload.get("rrf_rank_constant", 60)),
    )


def load_domain_specs(
    config_dir: Path | None = None,
    *,
    knowledge_variant: str = "v1",
) -> dict[str, DomainSpec]:
    resolved_dir = config_dir or DEFAULT_DOMAIN_CONFIG_DIR
    specs: dict[str, DomainSpec] = {}
    for path in sorted(resolved_dir.glob("*.yaml")):
        spec = load_domain_spec(path, knowledge_variant=knowledge_variant)
        specs[spec.domain_id] = spec
    if not specs:
        raise FileNotFoundError(f"No domain YAML files found in {resolved_dir}")
    return specs


def load_runtime_config(path: Path | None = None) -> RuntimeConfig:
    resolved_path = path or DEFAULT_RUNTIME_CONFIG_PATH
    if not resolved_path.exists():
        return RuntimeConfig()
    payload = yaml.safe_load(resolved_path.read_text(encoding="utf-8")) or {}
    base_dir = resolved_path.parent
    sentence_transformer_model = str(payload.get("sentence_transformer_model", RuntimeConfig.sentence_transformer_model))
    if sentence_transformer_model:
        sentence_transformer_model = str(resolve_repo_path(sentence_transformer_model, base_dir))
    router_sentence_transformer_model = str(payload.get("router_sentence_transformer_model", ""))
    if router_sentence_transformer_model:
        router_sentence_transformer_model = str(resolve_repo_path(router_sentence_transformer_model, base_dir))
    retrieval_repair_payload = payload.get("retrieval_repair", {}) or {}
    grounding_payload = payload.get("grounding", {}) or {}
    return RuntimeConfig(
        domain_config_dir=resolve_repo_path(
            str(payload.get("domain_config_dir", DEFAULT_DOMAIN_CONFIG_DIR)),
            base_dir,
        ),
        knowledge_variant=str(payload.get("knowledge_variant", "v1")),
        embedding_backend=str(payload.get("embedding_backend", "hybrid")),
        retrieval_variant=str(payload.get("retrieval_variant", "")),
        sentence_transformer_model=sentence_transformer_model,
        dense_index_backend=str(payload.get("dense_index_backend", "none")),
        router_backend=str(payload.get("router_backend", "keyword_tfidf")),
        router_embedding_backend=str(payload.get("router_embedding_backend", "")),
        router_sentence_transformer_model=router_sentence_transformer_model,
        agent_backend=str(payload.get("agent_backend", "native")),
        response_mode=str(payload.get("response_mode", "template")),
        model_path=resolve_repo_path(
            str(payload.get("model_path", REPO_ROOT / "models" / "Qwen3-4B-Instruct-2507")),
            base_dir,
        ),
        cpu_only=bool(payload.get("cpu_only", False)),
        local_model_max_new_tokens=int(payload.get("local_model_max_new_tokens", 192)),
        router_confidence_threshold=float(payload.get("router_confidence_threshold", 0.48)),
        query_expansion_mode=str(payload.get("query_expansion_mode", "adaptive")),
        query_rewrite_backend=str(payload.get("query_rewrite_backend", "rules")),
        rerank_backend=str(payload.get("rerank_backend", "cross-encoder")),
        cross_encoder_model=resolve_repo_path(
            str(payload.get("cross_encoder_model", REPO_ROOT / "models" / "bge-reranker-base")),
            base_dir,
        ),
        cross_encoder_batch_size=int(payload.get("cross_encoder_batch_size", 8)),
        cross_encoder_top_n=int(payload.get("cross_encoder_top_n", 10)),
        cross_encoder_fusion_weight=float(payload.get("cross_encoder_fusion_weight", 0.6)),
        orchestration=str(payload.get("orchestration", "classic")),
        log_runs=bool(payload.get("log_runs", False)),
        log_dir=resolve_repo_path(
            str(payload.get("log_dir", REPO_ROOT / "reports" / "runtime_logs")),
            base_dir,
        ),
        retrieval_repair=RetrievalRepairConfig(
            enabled=bool(retrieval_repair_payload.get("enabled", False)),
            max_retrieval_attempts=int(retrieval_repair_payload.get("max_retrieval_attempts", 3)),
            query_sufficiency_backend=str(
                retrieval_repair_payload.get("query_sufficiency_backend", "rules")
            ),
            history_resolution_backend=str(
                retrieval_repair_payload.get("history_resolution_backend", "rules")
            ),
            contextualize_backend=str(retrieval_repair_payload.get("contextualize_backend", "rules")),
            rewrite_backend=str(retrieval_repair_payload.get("rewrite_backend", "rules")),
            evidence_check_backend=str(retrieval_repair_payload.get("evidence_check_backend", "rules")),
            write_attempt_trace=bool(retrieval_repair_payload.get("write_attempt_trace", True)),
            accept_repair_score_delta=float(
                retrieval_repair_payload.get("accept_repair_score_delta", 0.2)
            ),
        ),
        grounding=GroundingConfig(
            claim_level_enabled=bool(grounding_payload.get("claim_level_enabled", False)),
            mode=_load_mode_text(grounding_payload.get("mode", "off")),
            claim_extraction_backend=str(grounding_payload.get("claim_extraction_backend", "rules")),
            claim_verifier_backend=str(grounding_payload.get("claim_verifier_backend", "rules")),
            claim_repair_backend=str(grounding_payload.get("claim_repair_backend", "template")),
            max_repair_attempts=int(grounding_payload.get("max_repair_attempts", 1)),
            high_risk_domains=tuple(
                str(item) for item in grounding_payload.get("high_risk_domains", ["medicare", "irs"])
            ),
            high_risk_force_verifier=bool(grounding_payload.get("high_risk_force_verifier", True)),
        ),
    )
