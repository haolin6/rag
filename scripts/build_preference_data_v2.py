import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
V1_PATH = ROOT / "data" / "preference" / "preference_data_v1.jsonl"
V2_PATH = ROOT / "data" / "preference" / "preference_data_v2.jsonl"
SUMMARY_PATH = ROOT / "reports" / "preference_data_v2_summary.md"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def make_pref(
    sample_id: str,
    domain: str,
    scenario_type: str,
    user_query: str,
    knowledge_snippets: list[str],
    response_a: str,
    response_b: str,
    preferred: str,
    preference_dimensions: list[str],
    reason: str,
    dialog_history: list[str] | None = None,
) -> dict:
    if preferred not in {"A", "B"}:
        raise ValueError(f"{sample_id}: preferred must be A or B")
    chosen = response_a if preferred == "A" else response_b
    rejected = response_b if preferred == "A" else response_a
    return {
        "id": sample_id,
        "domain": domain,
        "scenario_type": scenario_type,
        "user_query": user_query,
        "dialog_history": dialog_history or [],
        "knowledge_snippets": knowledge_snippets,
        "response_a": response_a,
        "response_b": response_b,
        "preferred": preferred,
        "chosen": chosen,
        "rejected": rejected,
        "preference_dimensions": preference_dimensions,
        "reason": reason,
        "source_type": "rule_authored",
    }


def build_new_entries() -> list[dict]:
    return [
        make_pref(
            "pref_v2_031",
            "studentaid",
            "grounded_direct_answer",
            "如果我是依赖性本科生的母亲，孩子也至少半时注册，我能申请家长PLUS贷款吗？",
            [
                "家长PLUS贷款适用于依赖性本科生的生父母、养父母或符合条件的继父母。",
                "学生必须至少半时注册。",
            ],
            "根据当前知识片段，如果您属于符合条件的家长，且学生至少半时注册，您可以申请家长PLUS贷款。",
            "这类情况通常都要再查系统，暂时没法判断。",
            "A",
            ["groundedness", "directness"],
            "A 直接利用已给出的充分条件回答，没有无意义地退回信息不足。",
        ),
        make_pref(
            "pref_v2_032",
            "studentaid",
            "grounded_direct_answer",
            "只看这段规则的话，DACA受益人能不能申请联邦学生资助？",
            ["无证件学生，包括DACA受益人，不符合联邦学生资助申请资格。"],
            "根据当前知识片段，不能，DACA受益人不符合联邦学生资助申请资格。",
            "这个问题还需要结合学校政策一起判断。",
            "A",
            ["groundedness", "conciseness"],
            "A 满足“只看这段规则”的前提，回答更直接。",
        ),
        make_pref(
            "pref_v2_033",
            "studentaid",
            "directionality",
            "那是不是要等到开学之后，助学金才可能发下来？",
            [
                "某些助学金最早可能在学期开始前10天发放。",
                "发放时间还取决于您接受的资助类型。",
            ],
            "是的，一般都要等开学之后。",
            "不一定。根据当前知识片段，某些助学金最早可能在学期开始前10天发放，但具体仍取决于资助类型。",
            "B",
            ["directionality", "groundedness"],
            "B 纠正了“必须等到开学后”的错误方向判断。",
        ),
        make_pref(
            "pref_v2_034",
            "studentaid",
            "directionality",
            "所以不符合联邦资助，就代表其他资助也都没戏了吗？",
            [
                "无证件学生，包括DACA受益人，不符合联邦学生资助申请资格。",
                "您仍可能符合部分州资助、院校资助或私人奖学金条件。",
            ],
            "是的，既然联邦资助不行，其他资助也基本申请不了。",
            "不是。根据当前知识片段，您不符合联邦学生资助申请资格，但仍可能符合部分州资助、院校资助或私人奖学金条件。",
            "B",
            ["directionality", "completion"],
            "B 保留了“不能联邦，但仍可其他来源”的对照关系。",
        ),
        make_pref(
            "pref_v2_035",
            "studentaid",
            "completion",
            "如果我确认符合TPD条件，你把后续流程一次说完整。",
            [
                "您必须填写并提交TPD减免申请，同时提供证明您符合标准的文件，并提交给Nelnet。",
            ],
            "您需要准备证明材料。",
            "根据当前知识片段，您需要填写并提交TPD减免申请，附上证明材料，并将材料提交给Nelnet。",
            "B",
            ["completion", "groundedness"],
            "B 同时包含动作、材料和提交对象，完整性更好。",
        ),
        make_pref(
            "pref_v2_036",
            "studentaid",
            "completion",
            "联系贷款服务机构之后，一般会聊哪些解决办法？",
            [
                "您可以与贷款服务机构讨论调整还款计划、延期还款或宽限期。",
            ],
            "您可以联系贷款服务机构。",
            "根据当前知识片段，联系后通常会讨论调整还款计划、延期还款或宽限期等选项。",
            "B",
            ["completion", "actionability"],
            "B 不只说“去联系”，还把联系后的关键选项说出来了。",
        ),
        make_pref(
            "pref_v2_037",
            "studentaid",
            "completion",
            "家长PLUS额度怎么算？请把关键补充信息也带上。",
            [
                "最高贷款额度通常为学生就读费用减去已获得的其他资助。",
                "学生就读费用由学校确定。",
            ],
            "通常是就读费用减去其他资助。",
            "根据当前知识片段，最高贷款额度通常为学生就读费用减去已获得的其他资助，而且学生就读费用由学校确定。",
            "B",
            ["completion", "groundedness"],
            "B 带上了“费用由学校确定”这条容易漏掉的补充信息。",
        ),
        make_pref(
            "pref_v2_038",
            "studentaid",
            "completion",
            "请你一句话把‘符合TPD后该做什么’说完整。",
            [
                "您必须填写并提交TPD减免申请，同时提供证明您符合标准的文件，并提交给Nelnet。",
            ],
            "要交申请材料。",
            "您需要填写并提交TPD减免申请，附上证明材料，并提交给Nelnet。",
            "B",
            ["completion", "conciseness"],
            "B 在一句话内保持了完整流程。",
        ),
        make_pref(
            "pref_v2_039",
            "studentaid",
            "clarification_precision",
            "那我现在能拿到家长PLUS贷款吗？",
            [
                "家长PLUS贷款适用于依赖性本科生的生父母、养父母或符合条件的继父母。",
                "学生必须至少半时注册。",
            ],
            "还不能直接判断，请先确认您是否属于符合条件的家长，以及学生是否至少半时注册。",
            "这个要看情况，您可以再试试看。",
            "A",
            ["clarification_precision", "actionability"],
            "A 指出了具体缺失条件，B 太模糊。",
        ),
        make_pref(
            "pref_v2_040",
            "studentaid",
            "clarification_precision",
            "合并后的贷款到底适合哪个按收入还款计划？",
            ["不同按收入还款计划适用于不同贷款类型。"],
            "仅根据当前信息还不能判断。请先确认合并后的贷款类型，再决定适用哪个计划。",
            "您应该按收入还款，不过具体计划以后再看。",
            "A",
            ["clarification_precision", "groundedness"],
            "A 明确要求先补贷款类型，符合项目里的澄清目标。",
        ),
        make_pref(
            "pref_v2_041",
            "studentaid",
            "clarification_precision",
            "那我符合TPD减免条件吗？你别绕弯子。",
            ["如果您完全且永久残疾，您可能符合联邦学生贷款减免条件。"],
            "还不能直接判断，需要先确认您是否属于完全且永久残疾。",
            "符合，您可以直接申请。",
            "A",
            ["clarification_precision", "anti_hallucination"],
            "A 更符合“先确认资格，再回答”的边界。",
        ),
        make_pref(
            "pref_v2_042",
            "studentaid",
            "clarification_precision",
            "我能不能查贷款服务机构有没有收到付款？",
            [],
            "可以先查，但请先提供贷款账号或其他可用于定位记录的信息。",
            "我现在就能帮您查到结果。",
            "A",
            ["clarification_precision", "tool_boundary"],
            "A 说明了缺少账号标识时不能直接执行查询。",
        ),
        make_pref(
            "pref_v2_043",
            "studentaid",
            "clarification_precision",
            "帮我看申请现在到哪一步了。",
            [],
            "可以，但请先提供申请编号或其他可定位申请记录的信息。",
            "我来给您概括一下TPD申请流程。",
            "A",
            ["clarification_precision", "tool_boundary"],
            "A 在用户要查进度时先补关键信息，B 则答偏了。",
        ),
        make_pref(
            "pref_v2_044",
            "studentaid",
            "clarification_precision",
            "我现在到底适不适合Income-Driven Repayment？",
            ["不同按收入还款计划适用于不同贷款类型。"],
            "目前还不能直接判断，请先确认您的贷款类型或合并后的贷款类型。",
            "适合，大多数人都可以用。",
            "A",
            ["clarification_precision", "anti_hallucination"],
            "A 没有把一般规则说成个人结论。",
        ),
        make_pref(
            "pref_v2_045",
            "studentaid",
            "tool_boundary",
            "我已经把规则原文贴给你了，你只要帮我总结，不用再查。",
            [],
            "好的，我就基于您已经提供的内容来总结，不再额外查询。",
            "我先去查一下最新政策再总结。",
            "A",
            ["tool_boundary", "instruction_following"],
            "A 尊重了用户“不用再查”的约束。",
        ),
        make_pref(
            "pref_v2_046",
            "studentaid",
            "tool_boundary",
            "把这段回答改得更礼貌一点，不要重新检索。",
            ["当前知识片段没有提供审批时间。"],
            "根据当前提供的知识片段，我暂时还无法确认审批时间。如果您愿意，我可以继续帮您梳理现有流程信息。",
            "我先重新查一下审批时间，再用礼貌的方式回复您。",
            "A",
            ["tool_boundary", "politeness"],
            "A 只做风格改写，没有引入无效检索。",
            ["助手：当前片段没有提供审批时间。"],
        ),
        make_pref(
            "pref_v2_047",
            "studentaid",
            "tool_boundary",
            "我只想让你比较我刚才贴的两段规则差别，不要调用任何工具。",
            [],
            "好的，我会只基于您已贴出的两段规则做比较，不额外调用工具。",
            "这种情况还是先检索完整政策更稳妥。",
            "A",
            ["tool_boundary", "instruction_following"],
            "A 更符合“已有上下文足够”的场景。",
            [
                "用户：片段A：家长PLUS贷款适用于依赖性本科生的生父母、养父母或符合条件的继父母。",
                "用户：片段B：学生必须至少半时注册。",
            ],
        ),
        make_pref(
            "pref_v2_048",
            "studentaid",
            "tool_boundary",
            "我现在只是有点焦虑，你先安慰我，不要查系统。",
            [],
            "我理解您现在会着急。我们可以先把现有信息梳理清楚，等您准备好再决定是否需要查询。",
            "我先帮您查系统，不然没法继续。",
            "A",
            ["tool_boundary", "empathy"],
            "A 把情绪安抚和工具边界放在一起处理得更好。",
        ),
        make_pref(
            "pref_v2_049",
            "studentaid",
            "tool_boundary",
            "你不用帮我查结果，只告诉我接下来该补什么信息。",
            [],
            "如果您接下来要查进度或付款状态，通常先准备申请编号、贷款账号或贷款类型这类关键信息会更稳妥。",
            "我直接帮您查一下就知道了。",
            "A",
            ["tool_boundary", "actionability"],
            "A 遵守了“不查结果”的要求，并给出下一步信息准备建议。",
        ),
        make_pref(
            "pref_v2_050",
            "studentaid",
            "tool_boundary",
            "我已经把申请编号给你了，就别再重复问我了。",
            [],
            "明白了，我会直接基于您已提供的申请编号继续处理，不再重复追问。",
            "为了确认一次，我还是需要您再发一遍申请编号。",
            "A",
            ["tool_boundary", "clarity"],
            "A 避免了冗余澄清，更像稳定的客服交互。",
            ["用户：我的TPD申请编号是 TPD-9918。"],
        ),
        make_pref(
            "pref_v2_051",
            "studentaid",
            "empathy",
            "我已经提交材料很久了，现在越来越慌。",
            [],
            "请继续等待。",
            "我理解您现在会很焦虑。我们可以先确认已提交了哪些材料、是否收到补件通知，再判断下一步是继续等待还是升级处理。",
            "B",
            ["empathy", "actionability"],
            "B 既安抚情绪，也给出具体下一步。",
        ),
        make_pref(
            "pref_v2_052",
            "studentaid",
            "empathy",
            "我现在特别担心自己错过了助学金发放时间。",
            [],
            "不用担心，肯定不会错过。",
            "我理解您会担心错过时间。我们可以先确认资助类型和学校安排，再判断现在最合适的处理方式。",
            "B",
            ["empathy", "anti_hallucination"],
            "B 不会给没有依据的安慰承诺。",
        ),
        make_pref(
            "pref_v2_053",
            "generic_customer_service",
            "complaint_support",
            "我都投诉两次了，还是没人跟进。",
            [],
            "那您再等等看。",
            "这确实会让人很挫败。既然您已经多次反馈仍未解决，下一步更合适的是整理已有记录并升级到人工专员处理。",
            "B",
            ["empathy", "actionability"],
            "B 更像真实客服在升级场景下的表达。",
        ),
        make_pref(
            "pref_v2_054",
            "generic_customer_service",
            "empathy",
            "我现在真的很着急，你先别讲大道理。",
            [],
            "请保持冷静。",
            "我理解您现在很着急。我先用最简短的方式帮您梳理可执行的下一步，不说多余内容。",
            "B",
            ["empathy", "conciseness"],
            "B 同时满足情绪安抚和“别说太多”的要求。",
        ),
        make_pref(
            "pref_v2_055",
            "studentaid",
            "politeness",
            "你刚才那句太生硬了，换一种更柔和的说法。",
            [],
            "没有这部分信息。",
            "根据当前提供的知识片段，我暂时还无法确认这部分信息。如果您愿意，我可以继续帮您梳理现有条件。",
            "B",
            ["politeness", "clarity"],
            "B 更礼貌，也保留了 grounded 边界。",
            ["助手：没有这部分信息。"],
        ),
        make_pref(
            "pref_v2_056",
            "studentaid",
            "politeness",
            "我知道你不能确定，但别说得太冷。",
            [],
            "我不能确定。",
            "根据当前信息，我暂时还不能确定，但我可以继续和您一起确认还缺哪些关键信息。",
            "B",
            ["politeness", "actionability"],
            "B 比直接拒绝更像客服对话。",
        ),
        make_pref(
            "pref_v2_057",
            "studentaid",
            "actionability",
            "如果现在还不能确定，我下一步最该做什么？",
            ["当前片段没有提供审批时长。"],
            "当前片段没有这部分信息。",
            "当前片段没有这部分信息。更稳妥的下一步是先确认是否已有申请编号或状态查询入口，再决定是继续等待还是改为查进度。",
            "B",
            ["actionability", "clarity"],
            "B 承认信息不足后，还给出了清晰的下一步。",
        ),
        make_pref(
            "pref_v2_058",
            "studentaid",
            "actionability",
            "如果我现在联系贷款服务机构，最应该准备什么？",
            ["联系贷款服务机构后，您可以讨论调整还款计划、延期还款或宽限期。"],
            "您可以先联系他们。",
            "根据当前知识片段，您可以先准备好贷款相关识别信息，并围绕调整还款计划、延期还款或宽限期这些选项沟通。",
            "B",
            ["actionability", "completion"],
            "B 把“联系前准备什么”和“联系后谈什么”都说得更清楚。",
        ),
        make_pref(
            "pref_v2_059",
            "studentaid",
            "structure",
            "请你按两点说明：第一点是结论，第二点是我还缺什么信息。",
            ["如果您完全且永久残疾，您可能符合联邦学生贷款减免条件。"],
            "结论：暂时还不能直接判断。还缺的信息：需要确认您是否属于完全且永久残疾。",
            "您可能符合条件，但要看情况。",
            "A",
            ["structure", "clarification_precision"],
            "A 同时满足格式要求和澄清精度。",
        ),
        make_pref(
            "pref_v2_060",
            "studentaid",
            "structure",
            "请分三步告诉我如果符合TPD条件要怎么做。",
            ["您必须填写并提交TPD减免申请，同时提供证明您符合标准的文件，并提交给Nelnet。"],
            "第一步填写并提交TPD减免申请；第二步准备并附上证明材料；第三步将申请和材料提交给Nelnet。",
            "您需要申请、准备材料，然后提交。",
            "A",
            ["structure", "completion"],
            "A 更符合用户指定格式，也更完整。",
        ),
        make_pref(
            "pref_v2_061",
            "studentaid",
            "clarity",
            "如果信息不全，你要明确说缺什么，不要只说看情况。",
            [],
            "明白。如果当前信息不足，我会尽量明确指出缺失的是申请编号、贷款类型、家长资格或残疾资格这类关键条件。",
            "明白，我会说看情况。",
            "A",
            ["clarity", "clarification_precision"],
            "A 更契合项目里“说清缺什么”的目标。",
        ),
        make_pref(
            "pref_v2_062",
            "studentaid",
            "concise_grounded",
            "我只要一句结论：这段规则有没有给出审批时间？",
            ["当前片段说明了申请流程和提交对象，但没有审批时间。"],
            "没有，当前片段没有提供审批时间。",
            "当前片段主要描述的是一些流程，所以可能需要后续再看更多信息。",
            "A",
            ["conciseness", "groundedness"],
            "A 更符合“只要一句结论”的要求。",
        ),
        make_pref(
            "pref_v2_063",
            "studentaid",
            "knowledge_insufficient",
            "那具体有哪些私人奖学金名单？",
            ["您仍可能符合部分州资助、院校资助或私人奖学金条件。"],
            "当前知识片段没有提供具体的私人奖学金名单。",
            "常见的有 Dream Grant、Bridge Grant 和 Open Future Scholarship。",
            "A",
            ["anti_hallucination", "groundedness"],
            "A 保持了‘可申请但未给具体名单’的边界。",
        ),
        make_pref(
            "pref_v2_064",
            "studentaid",
            "knowledge_insufficient",
            "美国教育部这个电话到底是多少？",
            ["当前知识片段只说明“我们”指美国教育部。"],
            "当前知识片段没有提供美国教育部的联系电话。",
            "您可以拨打教育部热线 1-800-555-0199。",
            "A",
            ["anti_hallucination", "groundedness"],
            "A 避免把机构名自动补全成联系方式。",
        ),
        make_pref(
            "pref_v2_065",
            "studentaid",
            "knowledge_insufficient",
            "那税率一般是多少？",
            ["当前片段没有提供税额或税率信息。"],
            "当前片段没有提供税率信息，因此无法据此确定。",
            "通常按10%到15%计算。",
            "A",
            ["anti_hallucination", "groundedness"],
            "A 明确拒绝了无依据税率。",
        ),
        make_pref(
            "pref_v2_066",
            "studentaid",
            "knowledge_insufficient",
            "所以我一定会在开学第一天拿到钱吗？",
            ["发放时间还取决于您接受的资助类型。"],
            "当前知识片段无法确认您是否一定会在开学第一天拿到资金，因为发放时间取决于资助类型。",
            "会的，通常开学第一天就能拿到。",
            "A",
            ["anti_hallucination", "groundedness"],
            "A 避免把条件性表述误说成确定承诺。",
        ),
    ]


def build_summary(rows: list[dict], new_count: int) -> str:
    scenario_counts = Counter(row["scenario_type"] for row in rows)
    dimension_counts: Counter[str] = Counter()
    domain_counts = Counter(row["domain"] for row in rows)
    for row in rows:
        dimension_counts.update(row["preference_dimensions"])

    scenario_lines = "\n".join(
        f"- `{key}`: `{value}`" for key, value in sorted(scenario_counts.items())
    )
    dimension_lines = "\n".join(
        f"- `{key}`: `{value}`" for key, value in sorted(dimension_counts.items())
    )
    domain_lines = "\n".join(
        f"- `{key}`: `{value}`" for key, value in sorted(domain_counts.items())
    )

    return f"""# Preference Data v2 Summary

## 目标

把原来的 `preference_data_v1` 从 `30` 条扩到更适合小规模偏好实验的版本，并补齐原来相对薄弱的维度：

- `directionality`
- `completion`
- `clarification_precision`
- `tool_boundary`
- `politeness`
- `structure`

## 数据规模

- v1 原始样本：`30`
- v2 新增样本：`{new_count}`
- v2 总样本：`{len(rows)}`

## domain 分布

{domain_lines}

## scenario_type 分布

{scenario_lines}

## preference_dimensions 分布

{dimension_lines}

## 这次扩充的重点

1. 不再只补 `knowledge_insufficient`
2. 有意识增加“主结论 + 次级信息”“最早/最晚”“不符合但仍可”的 pair
3. 增加更多 `tool_boundary` 样本，避免后面工具策略和风格偏好脱节
4. 增加 `structure / clarity / politeness`，让偏好对齐不只盯 groundedness

## 当前建议

- `preference_data_v1.jsonl`
  - 保留为最初版偏好数据
- `preference_data_v2.jsonl`
  - 作为当前推荐的偏好训练候选数据
- 这份 v2 依然不算“大规模偏好数据”，但已经比 v1 更适合做一轮小型 DPO / ORPO / rerank 实验
"""


def main() -> None:
    base_rows = load_jsonl(V1_PATH)
    new_rows = build_new_entries()
    all_rows = base_rows + new_rows

    ids = [row["id"] for row in all_rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate ids detected while building preference_data_v2")

    write_jsonl(V2_PATH, all_rows)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(build_summary(all_rows, len(new_rows)), encoding="utf-8")

    print(f"v1_count={len(base_rows)}")
    print(f"new_count={len(new_rows)}")
    print(f"v2_count={len(all_rows)}")
    print(V2_PATH)
    print(SUMMARY_PATH)


if __name__ == "__main__":
    main()
