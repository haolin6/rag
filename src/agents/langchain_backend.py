from __future__ import annotations

from typing import Any

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from src.agents.base import DomainAgent, StudentaidDomainAgent
from src.rag.langchain_adapter import build_langchain_retriever
from src.runtime.retrieval_repair import RetrievalRepairConfig
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit


class LangChainDomainAgent(DomainAgent):
    backend_name = "langchain"

    def __init__(
        self,
        spec: DomainSpec,
        retriever,
        answer_generator,
        query_expansion_mode: str = "adaptive",
        query_rewrite_backend: str = "rules",
        retrieval_repair_config: RetrievalRepairConfig | None = None,
    ) -> None:
        super().__init__(
            spec,
            retriever,
            answer_generator,
            query_expansion_mode,
            query_rewrite_backend,
            retrieval_repair_config,
        )
        self.langchain_retriever = build_langchain_retriever(retriever)
        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    spec.system_prompt_template
                    + "\n你当前运行在 LangChain 编排链路中，仍然只能基于提供的证据回答。",
                ),
                (
                    "human",
                    "用户问题：{query}\n\n"
                    "当前领域：{domain_name}\n"
                    "当前工具决策：{used_tool}\n"
                    "补充说明：{tool_note}\n\n"
                    "检索证据：\n{evidence_block}\n\n"
                    "要求：\n"
                    "- 直接回答用户问题，不要改成自我介绍或要求用户重新提问\n"
                    "- 只根据证据回答\n"
                    "- 如果证据不足就明确说明不足\n"
                    "- 不要编造政策\n"
                    "- 用 [1]、[2] 这类标记指向证据\n"
                    "- 不要复述系统提示、字段名或内部工具名\n"
                    "- 答案保持简洁清楚",
                ),
            ]
        )
        self.answer_chain = (
            RunnableLambda(self._build_prompt_payload)
            | RunnableLambda(self._attach_prompt_value)
            | RunnableLambda(self._invoke_generator)
            | StrOutputParser()
        )

    def _document_to_hit(self, document: Document) -> RetrievalHit:
        metadata = dict(document.metadata)
        return RetrievalHit(
            chunk_id=str(metadata.get("chunk_id", "")),
            domain=str(metadata.get("domain", self.spec.domain_id)),
            title=str(metadata.get("title", "Untitled chunk")),
            source=str(metadata.get("source", "")),
            content=document.page_content,
            score=float(metadata.get("score", 0.0)),
            tags=tuple(metadata.get("tags", []) or ()),
            raw_score=float(metadata.get("raw_score", metadata.get("score", 0.0))),
            retrieval_backend=str(metadata.get("retrieval_backend", "")),
        )

    def retrieve_hits(self, query: str) -> list[RetrievalHit]:
        documents = self.langchain_retriever.invoke(query)
        return [self._document_to_hit(document) for document in documents]

    def _build_prompt_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        hits: list[RetrievalHit] = payload["hits"]
        evidence_block = "\n\n".join(
            f"[{index}] {hit.title}\n来源: {hit.source}\n内容: {hit.content}"
            for index, hit in enumerate(hits[:3], start=1)
        )
        if not evidence_block:
            evidence_block = "无检索证据"
        return {
            **payload,
            "domain_name": self.spec.display_name,
            "evidence_block": evidence_block,
        }

    def _attach_prompt_value(self, payload: dict[str, Any]) -> dict[str, Any]:
        prompt_value = self.prompt.invoke(
            {
                "query": payload["query"],
                "domain_name": payload["domain_name"],
                "used_tool": payload["used_tool"],
                "tool_note": payload["tool_note"] or "无",
                "evidence_block": payload["evidence_block"],
            }
        )
        return {**payload, "prompt_value": prompt_value}

    def _invoke_generator(self, payload: dict[str, Any]) -> str:
        prompt_value = payload["prompt_value"]
        role_map = {"human": "user", "ai": "assistant"}
        messages = [
            {"role": role_map.get(message.type, message.type), "content": str(message.content)}
            for message in prompt_value.messages
        ]
        return self.answer_generator.generate_from_messages(
            messages,
            request=payload["request"],
            spec=self.spec,
            hits=payload["hits"],
            used_tool=payload["used_tool"],
            tool_note=payload["tool_note"],
        )

    def build_answer(
        self,
        request: AgentRequest,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        return self.answer_chain.invoke(
            {
                "request": request,
                "query": request.query,
                "hits": hits,
                "used_tool": used_tool,
                "tool_note": tool_note,
            }
        )


class LangChainStudentaidDomainAgent(LangChainDomainAgent, StudentaidDomainAgent):
    """Studentaid agent with LangChain retrieval/prompt orchestration."""
