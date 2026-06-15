from __future__ import annotations

import argparse
import gc
import inspect
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch
from peft import LoraConfig, PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from src.eval.aligned_oracle_generation_runner import (
    DEFAULT_CASES,
    build_oracle_prompt,
    load_jsonl,
    normalize_generation_case,
)
from src.runtime.config_loader import REPO_ROOT


DEFAULT_BASE_MODEL = REPO_ROOT / "models" / "Qwen3-4B-Instruct-2507"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_generation_model_compare_v1" / "predictions"
DEFAULT_SFT_ADAPTER = REPO_ROOT / "saves" / "qwen3-4b" / "doc2dial-studentaid-lora-sft-round4-boosters-v1"
DEFAULT_DPO_ADAPTER = REPO_ROOT / "saves" / "qwen3-4b" / "preference-dpo-v2-from-studentaid-round4"

SYSTEM_PROMPT = (
    "You are a public-service policy QA assistant. Answer using only the provided oracle evidence. "
    "If the evidence does not support a final answer, state that the information is insufficient. "
    "If one missing user detail is required, ask a concise clarification question. "
    "Do not invent deadlines, offices, personal status, or policy details. "
    "Do not include hidden reasoning."
)
THINKING_PATTERN = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)


@dataclass(frozen=True)
class ModelSpec:
    label: str
    adapter_path: Path | None


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _chat_prompt(tokenizer: Any, user_text: str) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_text},
    ]
    if hasattr(tokenizer, "apply_chat_template"):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return f"System: {SYSTEM_PROMPT}\n\nUser: {user_text}\n\nAssistant:"


def _strip_thinking(text: str) -> str:
    return THINKING_PATTERN.sub("", text).strip()


def _load_model(
    *,
    base_model_path: Path,
    adapter_path: Path | None,
    cpu_only: bool,
):
    tokenizer_source = adapter_path if adapter_path and (adapter_path / "tokenizer_config.json").exists() else base_model_path
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_source, trust_remote_code=True)
    load_kwargs: dict[str, Any] = {
        "trust_remote_code": True,
        "torch_dtype": "auto",
    }
    if cpu_only:
        load_kwargs["device_map"] = {"": "cpu"}
    else:
        load_kwargs["device_map"] = "auto"
    base_model = AutoModelForCausalLM.from_pretrained(base_model_path, **load_kwargs)
    model = base_model
    if adapter_path is not None:
        model = PeftModel.from_pretrained(
            base_model,
            adapter_path,
            config=_load_lora_config_compat(adapter_path),
        )
    model.eval()
    return tokenizer, model


def _load_lora_config_compat(adapter_path: Path) -> LoraConfig:
    payload = json.loads((adapter_path / "adapter_config.json").read_text(encoding="utf-8"))
    allowed = set(inspect.signature(LoraConfig).parameters)
    filtered = {key: value for key, value in payload.items() if key in allowed}
    return LoraConfig(**filtered)


def _generate_one(
    *,
    tokenizer: Any,
    model: Any,
    prompt: str,
    max_new_tokens: int,
) -> str:
    prompt_text = _chat_prompt(tokenizer, prompt)
    inputs = tokenizer(prompt_text, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return _strip_thinking(tokenizer.decode(generated, skip_special_tokens=True))


def _model_specs(args: argparse.Namespace) -> list[ModelSpec]:
    paths = {
        "base": None,
        "sft": repo_path(args.sft_adapter_path),
        "dpo": repo_path(args.dpo_adapter_path),
    }
    specs: list[ModelSpec] = []
    for label in args.models:
        specs.append(ModelSpec(label=label, adapter_path=paths[label]))
    return specs


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def run_model_predictions(
    *,
    cases_path: Path,
    output_dir: Path,
    base_model_path: Path,
    specs: list[ModelSpec],
    max_new_tokens: int,
    limit: int | None,
    cpu_only: bool,
) -> list[Path]:
    raw_cases = load_jsonl(cases_path)
    cases = [normalize_generation_case(row) for row in raw_cases]
    if limit is not None:
        cases = cases[:limit]

    output_paths: list[Path] = []
    for spec in specs:
        if spec.adapter_path is not None and not spec.adapter_path.exists():
            raise FileNotFoundError(f"Missing adapter for {spec.label}: {spec.adapter_path}")
        tokenizer, model = _load_model(
            base_model_path=base_model_path,
            adapter_path=spec.adapter_path,
            cpu_only=cpu_only,
        )
        rows: list[dict[str, Any]] = []
        for case in cases:
            started = time.perf_counter()
            prompt = build_oracle_prompt(case)
            response = _generate_one(
                tokenizer=tokenizer,
                model=model,
                prompt=prompt,
                max_new_tokens=max_new_tokens,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            rows.append(
                {
                    "schema_version": "eval_prediction_v1",
                    "case_id": case.case_id,
                    "id": case.case_id,
                    "model_label": spec.label,
                    "domain": case.domain,
                    "category": case.category,
                    "query": case.query,
                    "reference_answer": case.reference_answer,
                    "response_text": response,
                    "generation": {
                        "final_answer": response,
                        "draft_answer": response,
                        "needs_clarification": "?" in response,
                        "used_tool": "oracle_evidence_fixture",
                    },
                    "metadata": {
                        "adapter_path": str(spec.adapter_path) if spec.adapter_path else "",
                        "base_model_path": str(base_model_path),
                        "max_new_tokens": max_new_tokens,
                        "latency_ms": round(latency_ms, 4),
                    },
                }
            )
        output_path = output_dir / f"{spec.label}_predictions.jsonl"
        _write_jsonl(output_path, rows)
        output_paths.append(output_path)
        del model
        del tokenizer
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return output_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate D03 oracle-evidence predictions with real HF models.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--base-model-path", default=str(DEFAULT_BASE_MODEL))
    parser.add_argument("--sft-adapter-path", default=str(DEFAULT_SFT_ADAPTER))
    parser.add_argument("--dpo-adapter-path", default=str(DEFAULT_DPO_ADAPTER))
    parser.add_argument("--models", nargs="+", default=["base", "sft", "dpo"], choices=["base", "sft", "dpo"])
    parser.add_argument("--max-new-tokens", type=int, default=160)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--cpu-only", action="store_true")
    args = parser.parse_args()

    output_paths = run_model_predictions(
        cases_path=repo_path(args.cases),
        output_dir=repo_path(args.output_dir),
        base_model_path=repo_path(args.base_model_path),
        specs=_model_specs(args),
        max_new_tokens=args.max_new_tokens,
        limit=args.limit or None,
        cpu_only=bool(args.cpu_only),
    )
    print(json.dumps({"prediction_paths": [str(path) for path in output_paths]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
