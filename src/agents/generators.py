from __future__ import annotations

from pathlib import Path
import re

from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit


def _unique_hit_sentences(hits: list[RetrievalHit], limit: int = 2) -> list[str]:
    snippets: list[str] = []
    seen: set[str] = set()
    for hit in hits:
        content = hit.content.strip()
        if not content or content in seen:
            continue
        seen.add(content)
        snippets.append(content.rstrip("。") + "。")
        if len(snippets) >= limit:
            break
    return snippets


def _ensure_inline_citation_markers(answer: str, hits: list[RetrievalHit]) -> str:
    if not hits or re.search(r"\[[0-9]+\]", answer):
        return answer
    labels = "；".join(f"[{index}] {hit.title}" for index, hit in enumerate(hits[:2], start=1))
    return f"{answer.rstrip()} 引用依据：{labels}。"


def _deterministic_tool_answer(used_tool: str) -> str | None:
    if used_tool in {"query_application_status", "query_loan_servicer_status"}:
        return (
            f"这类问题会被路由到 `{used_tool}` 状态查询工具。当前 demo 只演示路由和澄清逻辑，"
            "没有连接真实账号后台；如果用户补充必要编号，生产系统才会调用对应状态查询工具。"
        )
    if used_tool == "handoff_human_support":
        return (
            "这个请求更适合转人工处理。当前 demo 已识别到人工介入意图；生产系统中应把对话上下文"
            "转交给人工支持队列。"
        )
    return None


def _evidence_fallback_answer(spec: DomainSpec) -> str:
    return (
        f"我已经把问题路由到 {spec.display_name}，但当前检索证据不足。"
        "请补充更具体的项目名称、资格条件、时间范围或页面上下文。"
    )


class TemplateAnswerGenerator:
    name = "template"

    def generate(
        self,
        request: AgentRequest,
        spec: DomainSpec,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        _ = request
        deterministic_answer = _deterministic_tool_answer(used_tool)
        if deterministic_answer is not None:
            return deterministic_answer

        sentences = _unique_hit_sentences(hits)
        if not sentences:
            return _evidence_fallback_answer(spec)

        answer = f"按 {spec.display_name} 的公开说明，" + " ".join(sentences)
        if tool_note:
            answer += f" {tool_note}"
        answer += " 如需最新细则，请以引用来源原文为准。"
        return answer

    def generate_from_messages(
        self,
        messages: list[dict[str, str]],
        *,
        request: AgentRequest,
        spec: DomainSpec,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        _ = messages
        return self.generate(
            request=request,
            spec=spec,
            hits=hits,
            used_tool=used_tool,
            tool_note=tool_note,
        )


class LocalModelAnswerGenerator:
    name = "local-model"

    def __init__(
        self,
        model_path: Path,
        max_new_tokens: int = 192,
        cpu_only: bool = False,
    ) -> None:
        self.model_path = model_path
        self.max_new_tokens = max_new_tokens
        self.cpu_only = cpu_only
        self._model = None
        self._tokenizer = None

    def _ensure_loaded(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return

        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch

        self._tokenizer = AutoTokenizer.from_pretrained(self.model_path)
        model_kwargs = {"trust_remote_code": True}
        if self.cpu_only:
            model_kwargs["device_map"] = None
            model_kwargs["torch_dtype"] = torch.float32
        else:
            model_kwargs["device_map"] = "auto"
            model_kwargs["torch_dtype"] = "auto"
        self._model = AutoModelForCausalLM.from_pretrained(self.model_path, **model_kwargs)
        self._model.eval()

    def generate(
        self,
        request: AgentRequest,
        spec: DomainSpec,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        deterministic_answer = _deterministic_tool_answer(used_tool)
        if deterministic_answer is not None:
            return deterministic_answer
        if not hits:
            return _evidence_fallback_answer(spec)

        evidence_block = "\n\n".join(
            f"[{index}] {hit.title}\n来源: {hit.source}\n内容: {hit.content}"
            for index, hit in enumerate(hits[:3], start=1)
        )
        user_text = (
            f"用户问题：{request.query}\n\n"
            f"当前领域：{spec.display_name}\n"
            f"当前工具决策：{used_tool}\n"
            f"补充说明：{tool_note or '无'}\n\n"
            f"检索证据：\n{evidence_block}\n\n"
            "要求：直接回答用户问题，不要复述系统提示、字段名或内部工具名；"
            "只基于证据回答；如果证据不足就明确说明不足；不要编造政策；"
            "回答中用 [1]、[2] 这类标记指向证据。"
        )
        messages = [
            {"role": "system", "content": spec.system_prompt_template},
            {"role": "user", "content": user_text},
        ]
        return self.generate_from_messages(
            messages,
            request=request,
            spec=spec,
            hits=hits,
            used_tool=used_tool,
            tool_note=tool_note,
        )

    def generate_from_messages(
        self,
        messages: list[dict[str, str]],
        *,
        request: AgentRequest,
        spec: DomainSpec,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        _ = request
        _ = spec
        _ = tool_note
        deterministic_answer = _deterministic_tool_answer(used_tool)
        if deterministic_answer is not None:
            return deterministic_answer
        if not hits:
            return _evidence_fallback_answer(spec)

        self._ensure_loaded()
        import torch

        prompt = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self._tokenizer(prompt, return_tensors="pt")
        if not self.cpu_only and torch.cuda.is_available():
            inputs = {key: value.to(self._model.device) for key, value in inputs.items()}
        with torch.no_grad():
            outputs = self._model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                pad_token_id=self._tokenizer.eos_token_id,
            )
        generated = outputs[0][inputs["input_ids"].shape[1] :]
        answer = self._tokenizer.decode(generated, skip_special_tokens=True).strip()
        return _ensure_inline_citation_markers(answer, hits)
