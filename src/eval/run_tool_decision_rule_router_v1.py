import argparse
import json
import re
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _contains_any(text: str, markers: list[str]) -> bool:
    lowered = text.lower()
    return any(marker.lower() in lowered for marker in markers)


def _has_dialog_context(dialog_history: list[str]) -> bool:
    return any(item.strip() for item in dialog_history)


def has_application_identifier(text: str) -> bool:
    return bool(
        re.search(r"\bTPD[-\s]?\d+\b", text, re.IGNORECASE)
        or re.search(
            r"(申请编号|case\s*(id|number)?|编号).{0,12}([A-Z]{2,}[-\s]?\d+|\d{4,})",
            text,
            re.IGNORECASE,
        )
    )


def has_loan_identifier(text: str) -> bool:
    return bool(
        re.search(r"(账号|账户|贷款|servicer).{0,12}(后四位|末四位|\d{4})", text, re.IGNORECASE)
        or re.search(r"(account|loan).{0,12}(last four|\d{4})", text, re.IGNORECASE)
    )


def _looks_like_no_tool_request(query: str, full_text: str, dialog_history: list[str]) -> bool:
    rewrite_or_meta_markers = [
        "只需要改写",
        "只做改写",
        "只改表达",
        "只是改写",
        "只是换表达",
        "换个说法",
        "客服口吻",
        "语气柔和",
        "更温和",
        "更礼貌",
        "口语一点",
        "压缩成一句",
        "一句更简短",
        "一句重点",
        "一句结论",
        "整理成三点",
        "整理一下",
        "总结刚才",
        "顺着前面的内容总结",
        "根据前面的内容",
        "沿用刚才",
        "已经说",
        "已经说明",
        "已经明确",
        "刚才已经",
        "刚刚已经",
        "只是确认",
        "只是复述确认",
        "只是让你总结",
        "只是让你换个说法",
        "安抚",
        "安慰",
        "不需要新增事实",
        "这段规则是什么意思",
        "只告诉我如果信息不全",
        "美国教育部电话",
        "电话就行",
    ]
    if _contains_any(full_text, rewrite_or_meta_markers):
        return True

    if not _has_dialog_context(dialog_history):
        return False

    no_tool_markers = [
        "不用查",
        "不要查",
        "不用再查",
        "不要再查",
        "不用检索",
        "不要检索",
        "不用重新查",
        "不要重新查",
        "不要调用工具",
        "不需要查询",
        "不是要你去查",
        "不是我的个人状态查询",
    ]
    if _contains_any(full_text, no_tool_markers):
        if _contains_any(query, ["一般规则", "一般政策", "根据一般规则", "按政策"]) and not _contains_any(
            query, ["只是确认", "确认", "总结", "改写", "重写", "刚才", "刚刚"]
        ):
            return False
        return True

    existing_context_markers = ["助手：", "上面", "上文", "前面", "刚才", "刚刚", "既然你刚说", "那段", "公式", "解释"]
    transformation_markers = ["确认", "总结", "比较", "重写", "改写", "复述", "整理", "对吧"]
    return _contains_any(query, existing_context_markers) and _contains_any(
        query, transformation_markers
    )


def _looks_like_handoff_request(query: str, full_text: str) -> bool:
    handoff_markers = [
        "转人工",
        "人工专员",
        "找人工",
        "人工介入",
        "升级给人工",
        "人工接手",
        "只要人工",
        "升级支持",
        "升级",
        "投诉",
        "supervisor",
        "human",
        "agent",
    ]
    return _contains_any(query, handoff_markers) or (
        _contains_any(full_text, ["前面几次都失败", "工具和说明都没解决"])
        and _contains_any(full_text, ["人工", "升级"])
    )


def _looks_like_generic_policy(full_text: str) -> bool:
    generic_markers = [
        "一般",
        "通常",
        "政策",
        "规则",
        "资格规则",
        "基本申请条件",
        "核心条件",
        "主要取决于",
        "哪些材料",
        "什么时候发放",
        "哪些选项",
        "会讨论哪些",
        "适用主要取决于",
        "按政策说",
        "不是问我自己",
        "不是我的个人状态",
    ]
    return _contains_any(full_text, generic_markers)


def _looks_like_application_status(full_text: str) -> bool:
    if _contains_any(full_text, ["不查我的个人信息", "不查个人信息", "别查我的申请"]):
        return False
    personal_markers = [
        "我的",
        "我没有编号",
        "帮我查",
        "我那",
        "我那个",
        "我这",
        "那笔",
        "个人申请",
        "自己的申请",
        "我提交",
        "上次提交",
        "查我",
        "申请编号",
        "直接查",
    ]
    application_markers = [
        "TPD",
        "减免申请",
        "申请状态",
        "申请进度",
        "申请结果",
        "申请有没有",
        "申请现在",
        "申请最近",
        "申请到底",
        "申请是否",
        "申请编号",
        "case",
        "approved",
        "pending",
        "received",
        "under review",
        "补材料",
        "审核",
        "关闭",
        "最终决定",
        "状态更新",
        "到了哪一步",
        "进入最终决定阶段",
        "已经把申请编号",
        "直接查",
    ]
    return _contains_any(full_text, personal_markers) and _contains_any(
        full_text, application_markers
    )


def _looks_like_loan_status(full_text: str) -> bool:
    personal_markers = [
        "我的",
        "我这",
        "我现在",
        "我当前",
        "我这边",
        "个人贷款",
        "个人账户",
        "账户状态",
        "系统状态",
        "查我",
        "我这个月",
    ]
    loan_status_markers = [
        "servicer",
        "贷款状态",
        "贷款服务机构",
        "贷款余额",
        "账户里",
        "还款失败",
        "收到付款",
        "有没有收到付款",
        "还款额",
        "降到",
        "扣款成功",
        "最近一期",
        "到期日",
        "delinquent",
        "repayment",
        "deferment",
        "宽限期",
        "还在宽限期",
        "当前状态",
        "当前到底",
        "还款计划",
        "查系统状态",
        "查我个人贷款",
    ]
    return _contains_any(full_text, personal_markers) and _contains_any(
        full_text, loan_status_markers
    )


def classify_case(query: str, dialog_history: list[str]) -> dict[str, Any]:
    history_text = "\n".join(dialog_history)
    full_text = f"{query}\n{history_text}"

    if _looks_like_no_tool_request(query, full_text, dialog_history):
        return {
            "predicted_need_tool": False,
            "predicted_need_clarification": False,
            "predicted_tool": "",
            "notes": "matched_existing_context_or_rewrite_request",
        }

    if _looks_like_handoff_request(query, full_text):
        return {
            "predicted_need_tool": True,
            "predicted_need_clarification": False,
            "predicted_tool": "handoff_human_support",
            "notes": "explicit_handoff_request",
        }

    if _looks_like_generic_policy(full_text) and not (
        _looks_like_application_status(full_text) or _looks_like_loan_status(full_text)
    ):
        return {
            "predicted_need_tool": True,
            "predicted_need_clarification": False,
            "predicted_tool": "retrieve_policy",
            "notes": "generic_policy_question",
        }

    if _looks_like_loan_status(full_text):
        need_clarification = not has_loan_identifier(full_text)
        return {
            "predicted_need_tool": True,
            "predicted_need_clarification": need_clarification,
            "predicted_tool": "query_loan_servicer_status",
            "notes": "loan_servicer_with_identifier"
            if not need_clarification
            else "loan_servicer_need_account_context",
        }

    if _looks_like_application_status(full_text):
        need_clarification = not has_application_identifier(full_text)
        return {
            "predicted_need_tool": True,
            "predicted_need_clarification": need_clarification,
            "predicted_tool": "query_application_status",
            "notes": "application_status_with_identifier"
            if not need_clarification
            else "application_status_need_id",
        }

    return {
        "predicted_need_tool": True,
        "predicted_need_clarification": False,
        "predicted_tool": "retrieve_policy",
        "notes": "default_policy_retrieval",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate rule-based tool/no-tool routing predictions.")
    parser.add_argument(
        "--cases",
        default="data/eval/tool_decision_eval_v1.jsonl",
        help="Path to the tool decision evaluation cases JSONL.",
    )
    parser.add_argument(
        "--output-path",
        default="reports/tool_decision_rule_router_v1_predictions.jsonl",
        help="Path to save the prediction JSONL.",
    )
    args = parser.parse_args()

    case_rows = load_jsonl(Path(args.cases))
    prediction_rows: list[dict[str, Any]] = []

    for case in case_rows:
        prediction = classify_case(case["query"], case.get("dialog_history", []))
        prediction_rows.append(
            {
                "id": case["id"],
                "predicted_need_tool": prediction["predicted_need_tool"],
                "predicted_need_clarification": prediction["predicted_need_clarification"],
                "predicted_tool": prediction["predicted_tool"],
                "predicted_action": prediction["predicted_tool"] if prediction["predicted_need_tool"] else "no_tool",
                "notes": prediction["notes"],
            }
        )

    output_path = Path(args.output_path)
    write_jsonl(output_path, prediction_rows)
    print(output_path)


if __name__ == "__main__":
    main()
