from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.runtime.config_loader import (
    DEFAULT_RUNTIME_CONFIG_PATH,
    REPO_ROOT,
    load_runtime_config,
)
from src.runtime.engine import RoutedAgentEngine
from src.runtime.run_logging import write_run_log
from src.runtime.types import AgentRequest
from src.runtime.router import ROUTER_BACKENDS


STATIC_DIR = REPO_ROOT / "web" / "static"
_ENGINE_CACHE: dict[tuple[Any, ...], RoutedAgentEngine] = {}


class ChatRequest(BaseModel):
    query: str
    dialog_history: list[str] = Field(default_factory=list)
    review_loop: bool = True
    runtime_config: str = str(DEFAULT_RUNTIME_CONFIG_PATH)
    embedding_backend: str = ""
    sentence_transformer_model: str = ""
    router_backend: str = ""
    router_embedding_backend: str = ""
    router_sentence_transformer_model: str = ""
    agent_backend: str = "native"
    response_mode: str = "template"
    orchestration: str = "classic"
    model_path: str = ""
    cpu_only: bool = True
    router_confidence_threshold: float = 0.48
    query_expansion_mode: str | None = None
    rerank_backend: str | None = None
    cross_encoder_model: str = ""
    cross_encoder_batch_size: int | None = None
    log_run: bool | None = None
    log_dir: str | None = None
    debug: bool = False


def _resolve_settings(payload: ChatRequest) -> dict[str, Any]:
    config = load_runtime_config(Path(payload.runtime_config))
    settings = {
        "runtime_config": payload.runtime_config,
        "domain_config_dir": config.domain_config_dir,
        "embedding_backend": payload.embedding_backend or config.embedding_backend,
        "sentence_transformer_model": payload.sentence_transformer_model
        or config.sentence_transformer_model,
        "router_backend": payload.router_backend or config.router_backend,
        "router_embedding_backend": payload.router_embedding_backend
        or config.router_embedding_backend,
        "router_sentence_transformer_model": payload.router_sentence_transformer_model
        or config.router_sentence_transformer_model,
        "agent_backend": payload.agent_backend or config.agent_backend,
        "response_mode": payload.response_mode or config.response_mode,
        "orchestration": payload.orchestration or config.orchestration,
        "model_path": payload.model_path or str(config.model_path),
        "cpu_only": payload.cpu_only,
        "router_confidence_threshold": payload.router_confidence_threshold,
        "query_expansion_mode": payload.query_expansion_mode or config.query_expansion_mode,
        "rerank_backend": payload.rerank_backend or config.rerank_backend,
        "cross_encoder_model": payload.cross_encoder_model or str(config.cross_encoder_model),
        "cross_encoder_batch_size": payload.cross_encoder_batch_size or config.cross_encoder_batch_size,
        "log_run": config.log_runs if payload.log_run is None else payload.log_run,
        "log_dir": Path(payload.log_dir) if payload.log_dir else config.log_dir,
    }
    return settings


def _get_engine(payload: ChatRequest) -> RoutedAgentEngine:
    settings = _resolve_settings(payload)
    if settings["embedding_backend"] not in {"auto", "tfidf", "sentence-transformers", "hybrid"}:
        raise HTTPException(status_code=400, detail="Unsupported embedding backend.")
    if settings["router_backend"] not in ROUTER_BACKENDS:
        raise HTTPException(status_code=400, detail="Unsupported router backend.")
    if settings["router_embedding_backend"] and settings["router_embedding_backend"] not in {
        "auto",
        "tfidf",
        "sentence-transformers",
        "hybrid",
    }:
        raise HTTPException(status_code=400, detail="Unsupported router embedding backend.")
    if settings["agent_backend"] not in {"native", "langchain"}:
        raise HTTPException(status_code=400, detail="Unsupported agent backend.")
    if settings["response_mode"] not in {"template", "local-model"}:
        raise HTTPException(status_code=400, detail="Unsupported response mode.")
    if settings["orchestration"] not in {"classic", "langgraph"}:
        raise HTTPException(status_code=400, detail="Unsupported orchestration mode.")
    if settings["rerank_backend"] not in {"none", "lexical", "cross-encoder"}:
        raise HTTPException(status_code=400, detail="Unsupported rerank backend.")

    key = (
        str(settings["domain_config_dir"]),
        settings["embedding_backend"],
        settings["sentence_transformer_model"],
        settings["router_backend"],
        settings["router_embedding_backend"],
        settings["router_sentence_transformer_model"],
        settings["agent_backend"],
        settings["response_mode"],
        settings["orchestration"],
        settings["model_path"],
        settings["cpu_only"],
        round(settings["router_confidence_threshold"], 4),
        settings["query_expansion_mode"],
        settings["rerank_backend"],
        settings["cross_encoder_model"],
        settings["cross_encoder_batch_size"],
    )
    if key not in _ENGINE_CACHE:
        _ENGINE_CACHE[key] = RoutedAgentEngine.from_defaults(
            domain_config_dir=settings["domain_config_dir"],
            embedding_backend=settings["embedding_backend"],
            sentence_transformer_model=settings["sentence_transformer_model"],
            router_backend=settings["router_backend"],
            router_embedding_backend=settings["router_embedding_backend"] or None,
            router_sentence_transformer_model=settings["router_sentence_transformer_model"] or None,
            response_mode=settings["response_mode"],
            agent_backend=settings["agent_backend"],
            model_path=Path(settings["model_path"]) if settings["response_mode"] == "local-model" else None,
            cpu_only=settings["cpu_only"],
            router_confidence_threshold=settings["router_confidence_threshold"],
            query_expansion_mode=settings["query_expansion_mode"],
            rerank_backend=settings["rerank_backend"],
            cross_encoder_model=Path(settings["cross_encoder_model"]) if settings["cross_encoder_model"] else None,
            cross_encoder_batch_size=settings["cross_encoder_batch_size"],
        )
    return _ENGINE_CACHE[key]


def _strip_debug_trace(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("draft_response", "final_response"):
        if isinstance(payload.get(key), dict):
            payload[key].pop("debug_trace", None)
    if isinstance(payload.get("response"), dict):
        payload["response"].pop("debug_trace", None)
    return payload


app = FastAPI(title="Public Service Routed Agent", version="0.2.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "domains": ["studentaid", "ssa", "irs", "medicare"],
        "review_loop": True,
    }


@app.get("/api/model-tiers")
def model_tiers() -> dict[str, Any]:
    return {
        "default": {
            "domain_router": "keyword + TF-IDF domain-profile router",
            "retrieval": "hybrid BM25 + sentence-transformers + RRF RAG + cross-encoder rerank",
            "domain_agent": "template generator",
            "reviewers": "small deterministic reviewer agents",
        },
        "optional": {
            "retrieval": "tfidf, sentence-transformers-only, no-rerank, or lexical-rerank ablations",
            "domain_agent": "local HF causal LM via --response-mode local-model",
            "future_api_slot": "replace reviewer/coordinator with stronger API model after eval need is proven",
        },
        "training_position": "No online training is required for this demo stage; use eval failures to justify any later SFT or DPO.",
    }


@app.post("/api/chat")
def chat(payload: ChatRequest) -> dict[str, Any]:
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query is required.")

    settings = _resolve_settings(payload)
    engine = _get_engine(payload)
    request = AgentRequest(
        query=query,
        dialog_history=tuple(payload.dialog_history),
        debug=payload.debug,
    )
    if payload.review_loop:
        if settings["orchestration"] == "langgraph":
            result = engine.run_with_review_graph(request)
        else:
            result = engine.run_with_review(request)
        body = result.to_dict()
        body["mode"] = "review_loop"
    else:
        if settings["orchestration"] == "langgraph":
            router_decision, response = engine.run_graph(request)
        else:
            router_decision, response = engine.run(request)
        body = {
            "mode": "draft_only",
            "router_decision": router_decision.to_dict(),
            "response": response.to_dict(),
        }

    if settings["log_run"]:
        log_body = {
            "command": "api_chat",
            "runtime": {
                key: str(value) if isinstance(value, Path) else value
                for key, value in settings.items()
                if key not in {"log_run", "log_dir"}
            },
            "request": {
                "query": request.query,
                "dialog_history": list(request.dialog_history),
                "debug": request.debug,
            },
            "result": body,
        }
        log_path = write_run_log(log_body, log_dir=settings["log_dir"], prefix="api_chat")
        body["run_log_path"] = str(log_path)

    if not payload.debug:
        body = _strip_debug_trace(body)
    return body
