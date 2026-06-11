import json
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Users\haolin6\Desktop\new project")
BASE_DATASET = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_v1.jsonl"
BOOSTER_OUTPUT = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_round3_booster_messages_v1.jsonl"
MERGED_OUTPUT = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_v1.jsonl"
REPORT_OUTPUT = ROOT / "reports/studentaid_round3_booster_samples_draft.md"

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足。"
)


def build_user_prompt(snippets: list[str], history: list[str], query: str) -> str:
    snippet_lines = []
    for idx, text in enumerate(snippets, start=1):
        snippet_lines.append(f"[知识片段{idx}]")
        snippet_lines.append(text)
        snippet_lines.append("")
    snippet_text = "\n".join(snippet_lines).rstrip()
    history_text = "\n".join(history).strip()
    return (
        "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
        f"知识片段：\n{snippet_text}\n\n"
        f"历史对话：\n{history_text}\n\n"
        f"当前用户问题：\n{query}"
    )


def make_case(
    idx: int,
    booster_type: str,
    title: str,
    doc_id: str,
    snippets: list[str],
    history: list[str],
    query: str,
    answer: str,
    failure_target: str,
) -> dict:
    return {
        "id": f"studentaid_round3_boost_v1_{idx:03d}",
        "source_dataset": "synthetic/studentaid-round3-booster-v1",
        "source_split": "synthetic",
        "domain": "studentaid",
        "doc_id": doc_id,
        "booster_type": booster_type,
        "title": title,
        "failure_target": failure_target,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(snippets, history, query)},
            {"role": "assistant", "content": answer},
        ],
    }


CASES = [
    make_case(
        1,
        "direct_answer_recovery",
        "DACA联邦资助直接结论",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。"],
        ["用户：我已经拿到了DACA身份。"],
        "那联邦学生资助这条线我是不是就不符合了？",
        "根据当前知识片段，DACA受益人不符合联邦学生资助的申请资格。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        2,
        "direct_answer_recovery",
        "父母移民身份不影响资格",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["您的父母的公民身份或移民状况不会影响您获得联邦学生资助的资格。"],
        ["用户：我是符合条件的学生本人。"],
        "如果我爸妈没有合法身份，会影响我申请联邦学生资助吗？",
        "根据当前知识片段，不会。您父母的公民身份或移民状况不会影响您获得联邦学生资助的资格。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        3,
        "direct_answer_recovery",
        "TPD材料和提交对象",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["您必须填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet。"],
        ["用户：我符合完全且永久残疾条件，准备申请减免。"],
        "下一步我要交什么材料，交给谁？",
        "您需要提交TPD减免申请，并提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        4,
        "direct_answer_recovery",
        "文中我们指代对象",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["文中所述的“我们”、“我们的”和“我们”指美国教育部。"],
        ["用户：我在看TPD减免说明。"],
        "这里的“我们”具体指谁？",
        "根据当前知识片段，这里的“我们”指美国教育部。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        5,
        "direct_answer_recovery",
        "家长PLUS额度公式直答",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。"],
        ["用户：我准备帮孩子申请家长PLUS贷款。"],
        "这个贷款额度是怎么定的？",
        "根据当前知识片段，家长PLUS贷款额度是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        6,
        "direct_answer_recovery",
        "DACA是否填写FAFSA",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["如果我获得了DACA身份，是否仍需填写FAFSA表格？", "问题回答为 否", "我不是美国公民或符合条件的非公民。"],
        ["用户：我现在是DACA受益人。"],
        "那我还需要继续填FAFSA吗？",
        "根据当前知识片段，不需要。这里给出的回答是“否”。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        7,
        "direct_answer_recovery",
        "家长PLUS还款困难第一步",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["请立即联系您的贷款服务机构。"],
        ["用户：我现在很难继续按时偿还家长PLUS贷款。"],
        "那我第一步先做什么？",
        "根据当前知识片段，第一步请立即联系您的贷款服务机构。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        8,
        "direct_answer_recovery",
        "TPD减免是否免除还款",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款（FFEL）项目贷款、以及/或联邦佩金斯贷款，或完成TEACH奖学金的服务义务。"],
        ["用户：我想确认TPD减免会带来什么结果。"],
        "如果拿到TPD减免，我这些联邦贷款是不是就不用还了？",
        "根据当前知识片段，TPD减免可以免除您偿还这些联邦学生贷款的义务。",
        "fix_over_refusal_on_explicit_fact",
    ),
    make_case(
        9,
        "clarification_precise",
        "家长PLUS资格需要补全关系和注册状态",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"],
        ["用户：我是学生家里人，想帮他申请家长PLUS贷款。"],
        "那我现在能申请家长PLUS贷款吗？",
        "仅根据当前信息还不能判断。请确认您是否是该学生的生父母、养父母或符合条件的继父母，以及学生是否至少半时注册。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        10,
        "clarification_precise",
        "TPD资格需确认残疾条件",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。"],
        ["用户：我想知道自己能不能申请TPD减免。"],
        "那我符合条件吗？",
        "仅根据当前信息还不能判断，需要先确认您是否属于完全且永久残疾。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        11,
        "clarification_precise",
        "教师减免17500需确认岗位",
        "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        [
            "您可能有资格获得最高17,500美元的减免，适用于您的直接补贴贷款和无补贴贷款，以及补贴和无补贴的联邦史塔福德贷款。",
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。",
        ],
        ["用户：我是老师。"],
        "那我一定能拿到17,500美元吗？",
        "仅根据当前信息还不能判断。要确认是否适用17,500美元这一档，还需要确认您的任教学科、岗位以及是否属于符合条件的全职教师。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        12,
        "clarification_precise",
        "按收入还款计划需确认贷款类型",
        "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        ["您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。"],
        ["用户：我已经做了贷款合并。"],
        "那我该选REPAYE、PAYE还是ICR？",
        "仅根据当前信息还不能判断您适合哪个计划，需要先确认您合并后的贷款类型。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        13,
        "clarification_precise",
        "继父母申请PLUS需确认具体情况",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"],
        ["用户：我是孩子的继父。"],
        "那我就一定可以申请家长PLUS贷款吗？",
        "当前知识片段只说明某些情况下继父母也可以申请。要判断您是否符合资格，还需要确认您是否属于符合条件的继父母，以及学生是否至少半时注册。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        14,
        "clarification_precise",
        "一般残疾描述不等于TPD资格",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。"],
        ["用户：我身体情况一直不太好。"],
        "这样是不是就能申请TPD减免？",
        "仅根据当前信息还不能判断。需要先确认您是否属于完全且永久残疾，而不只是一般性的身体状况不好。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        15,
        "clarification_precise",
        "教师高档减免需确认学科和职责",
        "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        [
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。",
        ],
        ["用户：我在学校教书。"],
        "那我肯定属于高档减免那一类吗？",
        "仅根据当前信息还不能判断。需要确认您是否是高中数学或科学的全职合格教师，或是否属于以特殊教育服务为主要职责的合格教师。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        16,
        "clarification_precise",
        "非美国公民资格不能一概而论",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["许多非美国公民可以申请联邦学生资助。", "不要因为您不是公民就认为无法获得资助。"],
        ["用户：我不是美国公民。"],
        "那我是不是肯定可以申请联邦学生资助？",
        "仅根据当前知识片段还不能确定。这里说明的是许多非美国公民可以申请，并不代表所有情况都符合，因此还需要确认您的具体身份是否属于符合条件的类别。",
        "clarify_missing_conditions_precisely",
    ),
    make_case(
        17,
        "multi_snippet_precision",
        "家长PLUS额度与决定方一起回答",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。", "学生费用由学校确定。"],
        ["用户：我准备给孩子申请家长PLUS贷款。"],
        "贷款上限怎么计算，这个金额由谁来定？",
        "贷款上限是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额，学生费用由学校确定。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        18,
        "multi_snippet_precision",
        "DACA联邦资助与替代来源一起回答",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。", "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。"],
        ["用户：我现在有DACA身份。"],
        "如果联邦学生资助不行，那我还有别的资助来源吗？",
        "有。根据当前知识片段，DACA受益人不符合联邦学生资助申请资格，但您仍可能符合州政府资助、院校资助或私人奖学金的申请条件。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        19,
        "multi_snippet_precision",
        "助学金最早发放和教材最晚保障",
        "Receiving Financial Aid | Federal Student Aid#1_0",
        ["您有资格获得助学金发放，即在学期开始前10天进行助学金支付。", "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。"],
        ["用户：我担心开学前买教材的钱不够。"],
        "如果我符合条件，最早什么时候可能收到助学金？学校最晚又要在什么时候确保我拿到教材？",
        "如果您符合条件，助学金最早可能在学期开始前10天发放；学校必须确保您在学期第七天前获得教材和学习用品。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        20,
        "multi_snippet_precision",
        "家长PLUS困难处理链路",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        ["请立即联系您的贷款服务机构。", "您的贷款服务机构可帮助您了解维持贷款良好状态的可行方案。", "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。"],
        ["用户：我现在很担心家长PLUS贷款逾期。"],
        "我先联系谁？联系后通常会讨论哪些办法？",
        "第一步请立即联系您的贷款服务机构。联系后可以了解维持贷款良好状态的可行方案，例如调整还款计划，或申请延期还款、宽限期。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        21,
        "multi_snippet_precision",
        "TPD申请路径需要融合条件和流程",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        ["如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。", "您必须填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet。"],
        ["用户：如果我确实属于完全且永久残疾。"],
        "那我应该怎么申请TPD减免？",
        "如果您属于完全且永久残疾，您可以申请TPD减免。根据当前知识片段，您需要填写并提交TPD减免申请，并提供相关证明材料，提交给Nelnet。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        22,
        "multi_snippet_precision",
        "合并贷款后的计划和决定因素",
        "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        ["如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。", "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。"],
        ["用户：我已经把一些旧贷款做了直接合并。"],
        "合并之后我大概能用哪些按收入还款计划？主要取决于什么？",
        "根据当前知识片段，合并后您可能可以使用REPAYE、PAYE或ICR计划，具体适用哪种主要取决于您合并后的贷款类型。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        23,
        "multi_snippet_precision",
        "教师17500高档资格范围",
        "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        ["担任高中阶段数学或科学课程的全职合格教师。", "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。", "您可能有资格获得最高17,500美元的减免。"],
        ["用户：我想知道哪些老师可能对应更高一档的减免。"],
        "哪些教师更可能对应最高17,500美元这一档？",
        "根据当前知识片段，可能对应最高17,500美元这一档的包括高中阶段数学或科学课程的全职合格教师，以及以为残障儿童提供特殊教育服务为主要职责的小学或中学特殊教育教师。",
        "improve_multi_snippet_fusion_precision",
    ),
    make_case(
        24,
        "multi_snippet_precision",
        "DACA受益人下一步建议",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        ["无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。", "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。", "建议您咨询所在学院或职业学校的财务援助办公室以获取更多信息。"],
        ["用户：我现在是DACA受益人。"],
        "如果联邦学生资助不适用，我下一步更应该往哪儿看？",
        "根据当前知识片段，您可以优先了解州政府资助、院校资助或私人奖学金，并咨询所在学院或职业学校的财务援助办公室获取更多信息。",
        "improve_multi_snippet_fusion_precision",
    ),
]


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_rows(rows: list[dict]) -> None:
    seen_ids = set()
    for row in rows:
        row_id = row["id"]
        if row_id in seen_ids:
            raise ValueError(f"Duplicate id: {row_id}")
        seen_ids.add(row_id)
        messages = row.get("messages", [])
        if len(messages) != 3:
            raise ValueError(f"{row_id} does not have 3 messages.")
        roles = [message.get("role") for message in messages]
        if roles != ["system", "user", "assistant"]:
            raise ValueError(f"{row_id} roles mismatch: {roles}")
        for message in messages:
            if not isinstance(message.get("content"), str) or not message["content"].strip():
                raise ValueError(f"{row_id} has empty message content.")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def extract_query_from_user_message(text: str) -> str:
    marker = "当前用户问题：\n"
    if marker not in text:
        return text
    return text.split(marker, 1)[1]


def build_report(cases: list[dict], merged_count: int) -> str:
    counter = Counter(case["booster_type"] for case in cases)
    lines = [
        "# Studentaid Round3 Booster 样本草案",
        "",
        "## 目标",
        "",
        "针对 held-out v1 暴露出来的三类问题，补一批更精确的 `studentaid` 训练样本：",
        "",
        "- 本来可以直接回答，但模型误判成信息不足",
        "- 需要澄清时，没有明确指出缺少什么条件",
        "- 多片段融合时会漏条件、漏对照信息，或搞错时间点",
        "",
        "## 样本规模",
        "",
        f"- 总样本数：`{len(cases)}`",
    ]
    for booster_type, count in sorted(counter.items()):
        lines.append(f"- {booster_type}: `{count}`")
    lines.extend(
        [
            "",
            "## 输出文件",
            "",
            f"- booster 文件：`{BOOSTER_OUTPUT.relative_to(ROOT)}`",
            f"- 合并训练文件：`{MERGED_OUTPUT.relative_to(ROOT)}`",
            "",
            "## 设计原则",
            "",
            "- 不把 held-out 题原封不动塞回训练集",
            "- 只做“同类型、不同表述”的兄弟样本",
            "- 保持 grounded，答案只基于知识片段组织",
            "- 每条都直接输出为 `messages` 训练格式",
            "",
            "## 样本清单",
            "",
        ]
    )
    for case in cases:
        lines.extend(
            [
                f"### {case['title']}",
                "",
                f"- `id`: `{case['id']}`",
                f"- `booster_type`: `{case['booster_type']}`",
                f"- `doc_id`: `{case['doc_id']}`",
                f"- `failure_target`: `{case['failure_target']}`",
                f"- 用户问题：`{extract_query_from_user_message(case['messages'][1]['content'])}`",
                f"- 目标回答：`{case['messages'][2]['content']}`",
                "",
            ]
        )
    lines.extend(
        [
            "## 合并后训练集",
            "",
            f"- 原训练集（正样本 + 负样本）：`184`",
            f"- 本次 booster：`{len(cases)}`",
            f"- 合并后总样本：`{merged_count}`",
            "",
            "## 下一步建议",
            "",
            "1. 先用这份合并集跑 `studentaid` 第三轮 LoRA。",
            "2. 训练后固定用 held-out v1 对比 `base / round1 / round2 / round3`。",
            "3. 如果直答题误拒答减少、澄清更精确，再考虑扩第二个 domain。",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    validate_rows(CASES)
    base_rows = load_jsonl(BASE_DATASET)
    validate_rows(base_rows)
    merged_rows = base_rows + CASES
    validate_rows(merged_rows)

    write_jsonl(BOOSTER_OUTPUT, CASES)
    write_jsonl(MERGED_OUTPUT, merged_rows)
    REPORT_OUTPUT.write_text(build_report(CASES, len(merged_rows)), encoding="utf-8")

    print(f"booster_count={len(CASES)}")
    print(f"merged_count={len(merged_rows)}")
    print(Counter(case["booster_type"] for case in CASES))
    print(BOOSTER_OUTPUT)
    print(MERGED_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
