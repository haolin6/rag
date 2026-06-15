from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.aligned_router_eval_dataset import (
    build_router_cases,
    normalize_router_case,
    validate_router_cases,
)
from src.eval.aligned_router_ablation_runner import run_aligned_router_ablation
from src.eval.aligned_router_eval_runner import runtime_config_for_router_variant
from src.rag.embeddings import TfidfCharNgramEmbedder
from src.runtime.config_loader import RuntimeConfig
from src.runtime.router import DomainRouter
from src.runtime.types import DomainSpec


class AlignedRouterEvalDatasetTest(unittest.TestCase):
    def test_smoke_dataset_matches_d01_counts(self) -> None:
        cases, boundary_candidates, _ = build_router_cases(profile="smoke")
        errors, stats = validate_router_cases(cases, profile="smoke")

        self.assertEqual(errors, [])
        self.assertEqual(boundary_candidates, [])
        self.assertEqual(stats["case_count"], 40)
        self.assertEqual(
            stats["class_counts"],
            {
                "boundary_or_fallback": 8,
                "context_dependent_domain": 8,
                "direct_single_domain": 24,
            },
        )
        self.assertEqual(
            stats["direct_by_domain"],
            {"dmv": 6, "ssa": 6, "studentaid": 6, "va": 6},
        )
        self.assertEqual(
            stats["context_by_domain"],
            {"dmv": 2, "ssa": 2, "studentaid": 2, "va": 2},
        )

    def test_formal_dataset_and_boundary_candidates_match_d01_counts(self) -> None:
        cases, boundary_candidates, _ = build_router_cases(profile="formal")
        errors, stats = validate_router_cases(cases, profile="formal")
        candidate_errors, candidate_stats = validate_router_cases(boundary_candidates)

        self.assertEqual(errors, [])
        self.assertEqual(candidate_errors, [])
        self.assertEqual(stats["case_count"], 120)
        self.assertEqual(stats["class_counts"]["direct_single_domain"], 72)
        self.assertEqual(stats["class_counts"]["context_dependent_domain"], 24)
        self.assertEqual(stats["class_counts"]["boundary_or_fallback"], 24)
        self.assertEqual(candidate_stats["case_count"], 24)
        self.assertEqual(candidate_stats["split_counts"], {"boundary_candidate": 24})

    def test_normalizer_maps_eval_case_v1_to_router_case(self) -> None:
        cases, _, _ = build_router_cases(profile="smoke")
        boundary = next(row for row in cases if row["case_category"] == "boundary_or_fallback")
        normalized = normalize_router_case(boundary)

        self.assertEqual(normalized["id"], boundary["case_id"])
        self.assertEqual(normalized["track"], "doc2dial_aligned_runtime")
        self.assertTrue(normalized["should_abstain"])
        self.assertEqual(normalized["expected_domain"], "")

    def test_router_variant_config_keeps_dense_router_separate_from_retriever(self) -> None:
        config = RuntimeConfig(embedding_backend="tfidf", sentence_transformer_model="")

        dense_config = runtime_config_for_router_variant(config, "dense")

        self.assertEqual(dense_config.embedding_backend, "tfidf")
        self.assertEqual(dense_config.router_backend, "dense_profile")
        self.assertEqual(dense_config.router_embedding_backend, "sentence-transformers")
        self.assertTrue(dense_config.router_sentence_transformer_model)

    def test_bm25_router_backend_routes_exact_profile_match(self) -> None:
        specs = {
            "dmv": DomainSpec(
                domain_id="dmv",
                display_name="DMV",
                description="Driver licenses, vehicle registration, plates, insurance letters.",
                knowledge_source_paths=(),
                retrieval_top_k=3,
                clarification_policy="clarify",
                allowed_tools=("retrieve_knowledge",),
                system_prompt_template="system",
                routing_keywords=("license", "registration", "plates"),
            ),
            "ssa": DomainSpec(
                domain_id="ssa",
                display_name="SSA",
                description="Social Security benefits, SSI, SSDI, retirement benefits.",
                knowledge_source_paths=(),
                retrieval_top_k=3,
                clarification_policy="clarify",
                allowed_tools=("retrieve_knowledge",),
                system_prompt_template="system",
                routing_keywords=("ssi", "ssdi", "retirement"),
            ),
        }
        router = DomainRouter(
            specs=specs,
            embedder_builder=TfidfCharNgramEmbedder,
            query_expansion_mode="none",
            router_backend="bm25_profile",
        )

        decision = router.route("Can I replace my license plates?")

        self.assertEqual(decision.domain, "dmv")
        self.assertIn("router_backend=bm25_profile", decision.reason)

    def test_router_ablation_report_is_router_only_eval_report_v1(self) -> None:
        cases, _, _ = build_router_cases(profile="smoke")
        runtime_config = {
            "domain_config_dir": "configs/domains_doc2dial_runtime",
            "embedding_backend": "tfidf",
            "router_backend": "keyword_tfidf",
            "router_embedding_backend": "tfidf",
            "router_confidence_threshold": 0.35,
            "query_expansion_mode": "none",
            "query_rewrite_backend": "rules",
            "rerank_backend": "none",
            "agent_backend": "native",
            "response_mode": "template",
            "model_path": "",
            "sentence_transformer_model": "",
            "cross_encoder_model": "",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases_path = tmp / "aligned_router_eval_smoke_v1.jsonl"
            runtime_config_path = tmp / "runtime.yaml"
            with cases_path.open("w", encoding="utf-8") as handle:
                for row in cases:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            runtime_config_path.write_text(
                "\n".join(f"{key}: {json.dumps(value)}" for key, value in runtime_config.items()),
                encoding="utf-8",
            )

            report = run_aligned_router_ablation(
                cases_path=cases_path,
                runtime_config_path=runtime_config_path,
                output_dir=tmp / "ablation",
                run_id="unit_router_ablation",
                variants=["tfidf", "bm25", "keyword_tfidf"],
                validation_profile="smoke",
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_router_ablation_v1")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("tfidf.aligned_domain_accuracy", metric_names)
        self.assertIn("keyword_tfidf.aligned_boundary_fallback_accuracy", metric_names)
        self.assertFalse({"tfidf.span_hit_at_20", "bm25.unsupported_claim_rate"} & metric_names)


if __name__ == "__main__":
    unittest.main()
