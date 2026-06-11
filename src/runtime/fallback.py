from __future__ import annotations

from src.runtime.types import AgentRequest, AgentResponse, RouterDecision


class FallbackAgent:
    def __init__(self, domain_labels: dict[str, str]) -> None:
        self.domain_labels = domain_labels

    def respond(self, request: AgentRequest, decision: RouterDecision) -> AgentResponse:
        _ = request
        if decision.top2_domains:
            readable_domains = " 或 ".join(
                self.domain_labels.get(domain_id, domain_id) for domain_id in decision.top2_domains
            )
            answer = (
                "我暂时不能高置信度地判断你属于哪个公共服务领域。"
                f"请补充你更接近 {readable_domains} 中的哪一类问题，"
                "或者直接说明你关注的是学生资助、社保、税务还是 Medicare。"
            )
        else:
            answer = (
                "我还不能确定你的问题属于学生资助、社保、税务还是 Medicare。"
                "请补充项目名称、计划名称或你想查询的具体事项。"
            )
        debug_trace = (
            {
                "stage": "fallback",
                "router_decision": decision.to_dict(),
            },
        )
        return AgentResponse(
            domain="fallback",
            answer=answer,
            citations=(),
            needs_clarification=True,
            used_tool="ask_clarification",
            debug_trace=debug_trace,
            final_task_success=False,
        )
