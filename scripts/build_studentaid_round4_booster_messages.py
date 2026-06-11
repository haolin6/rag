import json
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Users\haolin6\Desktop\new project")
BASE_DATASET = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_v1.jsonl"
BOOSTER_OUTPUT = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_round4_booster_messages_v1.jsonl"
MERGED_OUTPUT = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_round4_v1.jsonl"
REPORT_OUTPUT = ROOT / "reports/studentaid_round4_booster_samples_draft.md"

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
        "id": f"studentaid_round4_boost_v1_{idx:03d}",
        "source_dataset": "synthetic/studentaid-round4-booster-v1",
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
        "directionality_precision",
        "DACA联邦不适用但仍有其他来源",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。",
        ],
        ["用户：我现在是DACA受益人。"],
        "那是不是联邦这条路不行，但我仍然可以看看学校资助或私人奖学金？",
        "是的。根据当前知识片段，DACA受益人不符合联邦学生资助申请资格，但您仍可能符合州政府资助、院校资助或私人奖学金的申请条件。",
        "fix_not_but_still_relation",
    ),
    make_case(
        2,
        "directionality_precision",
        "DACA不是完全没有渠道",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。",
            "建议您咨询所在学院或职业学校的财务援助办公室以获取更多信息。",
        ],
        ["用户：我担心自己完全没有任何资助机会。"],
        "如果我是DACA受益人，是不是就完全没有任何资助渠道了？",
        "不是。根据当前知识片段，DACA受益人不符合联邦学生资助申请资格，但仍可能申请州政府资助、院校资助或私人奖学金，并可咨询学校财务援助办公室获取更多信息。",
        "fix_not_but_still_relation",
    ),
    make_case(
        3,
        "directionality_precision",
        "助学金最早教材最晚",
        "Receiving Financial Aid | Federal Student Aid#1_0",
        [
            "您有资格获得助学金发放，即在学期开始前10天进行助学金支付。",
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。",
        ],
        ["用户：我想安排开学前后的花销。"],
        "如果我符合条件，钱最早什么时候可能发下来？学校最晚又要在什么时候保证我能拿到教材？",
        "根据当前知识片段，如果您符合条件，助学金最早可能在学期开始前10天发放；学校必须确保您在学期第七天前获得教材和学习用品。",
        "fix_earliest_latest_relation",
    ),
    make_case(
        4,
        "directionality_precision",
        "教材最晚发放最早反向提问",
        "Receiving Financial Aid | Federal Student Aid#1_0",
        [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。",
            "您有资格获得助学金发放，即在学期开始前10天进行助学金支付。",
        ],
        ["用户：我在核对学校和资助发放的时间安排。"],
        "学校最迟要在什么时候让我拿到教材？如果条件满足，助学金最早又能在什么时候发放？",
        "根据当前知识片段，学校最迟应在学期第七天前确保您拿到教材和学习用品；如果条件满足，助学金最早可能在学期开始前10天发放。",
        "fix_earliest_latest_relation",
    ),
    make_case(
        5,
        "directionality_precision",
        "非美国公民并非一定没资格",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        [
            "许多非美国公民可以申请联邦学生资助。",
            "不要因为您不是公民就认为无法获得资助。",
        ],
        ["用户：我不是美国公民。"],
        "那是不是只要不是美国公民，就肯定不能申请联邦学生资助？",
        "不是。根据当前知识片段，许多非美国公民仍然可以申请联邦学生资助，因此不能因为不是公民就直接认定没有资格。",
        "fix_not_always_relation",
    ),
    make_case(
        6,
        "directionality_precision",
        "合并后并非不能走按收入还款",
        "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        [
            "如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。",
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。",
        ],
        ["用户：我已经把一些旧贷款做了直接合并。"],
        "那是不是一做合并，就反而不能走按收入还款了？",
        "不是。根据当前知识片段，把相关贷款合并为直接合并贷款后，可以在按收入还款计划下偿还；具体可用的计划可能是REPAYE、PAYE或ICR，取决于贷款类型。",
        "fix_not_always_relation",
    ),
    make_case(
        7,
        "directionality_precision",
        "特殊教育仍可能17500",
        "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        [
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。",
            "您可能有资格获得最高17,500美元的减免。",
        ],
        ["用户：我不是高中数学老师。"],
        "那如果我不是高中数学或科学老师，但我是为残障儿童提供服务的特殊教育教师，仍然可能对应17,500美元这一档吗？",
        "是的。根据当前知识片段，除了高中数学或科学课程的全职合格教师外，主要职责是为有残疾儿童提供特殊教育服务的小学或中学特殊教育教师，也可能对应最高17,500美元这一档。",
        "fix_not_but_still_relation",
    ),
    make_case(
        8,
        "directionality_precision",
        "TPD减免可免除TEACH义务",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        [
            "如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。",
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款（FFEL）项目贷款、以及/或联邦佩金斯贷款，或完成TEACH奖学金的服务义务。",
        ],
        ["用户：我在看TPD减免说明。"],
        "如果我符合TPD减免条件，是不是仍然必须继续完成TEACH奖学金的服务义务？",
        "不是。根据当前知识片段，如果您符合TPD减免条件，TPD减免可以免除您完成TEACH奖学金服务义务。",
        "fix_not_still_relation",
    ),
    make_case(
        9,
        "completion_precision",
        "TPD材料对象流程完整回答",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        [
            "您必须填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet。",
        ],
        ["用户：我已经确认自己符合完全且永久残疾条件。"],
        "那我正式申请时，需要做哪几件事？",
        "根据当前知识片段，您需要填写并提交TPD减免申请，提供证明您符合完全且永久残疾认定标准的材料，并将这些材料提交给Nelnet。",
        "complete_process_answer",
    ),
    make_case(
        10,
        "completion_precision",
        "家长PLUS困难处理完整链路",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        [
            "请立即联系您的贷款服务机构。",
            "您的贷款服务机构可帮助您了解维持贷款良好状态的可行方案。",
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。",
        ],
        ["用户：我最近很担心家长PLUS贷款逾期。"],
        "那我接下来应该怎么处理，别只说第一步，后面通常会谈哪些方案？",
        "根据当前知识片段，第一步应立即联系您的贷款服务机构。联系后可以了解维持贷款良好状态的可行方案，例如调整还款计划，或申请延期还款、宽限期，以暂时暂停或减少贷款还款。",
        "complete_process_answer",
    ),
    make_case(
        11,
        "completion_precision",
        "家长PLUS额度与决定者完整说全",
        "Parent PLUS Loans | Federal Student Aid#1_0",
        [
            "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。",
            "学生费用由学校确定。",
        ],
        ["用户：我在评估家长PLUS贷款额度。"],
        "你把额度怎么算和这个费用由谁决定，一次说完整。",
        "根据当前知识片段，家长PLUS贷款额度是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额，而学生费用由学校确定。",
        "complete_formula_and_owner",
    ),
    make_case(
        12,
        "completion_precision",
        "DACA替代资助与咨询建议一起答",
        "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。",
            "建议您咨询所在学院或职业学校的财务援助办公室以获取更多信息。",
        ],
        ["用户：我是DACA受益人，想知道接下来还能做什么。"],
        "那除了告诉我联邦不适用之外，也把我接下来还能看的方向一起说全。",
        "根据当前知识片段，DACA受益人不符合联邦学生资助申请资格；但您仍可能申请州政府资助、院校资助或私人奖学金，并建议咨询所在学院或职业学校的财务援助办公室获取更多信息。",
        "complete_main_and_followup",
    ),
    make_case(
        13,
        "completion_precision",
        "教师17500类别与额度一起答",
        "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        [
            "您可能有资格获得最高17,500美元的减免。",
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。",
        ],
        ["用户：我想知道更高一档教师贷款减免对应哪些教师。"],
        "别只告诉我岗位，也把金额一起说上。",
        "根据当前知识片段，可能对应最高17,500美元减免的包括高中阶段数学或科学课程的全职合格教师，以及以为有残疾儿童提供特殊教育服务为主要职责的小学或中学特殊教育教师。",
        "complete_category_and_amount",
    ),
    make_case(
        14,
        "completion_precision",
        "按收入还款计划与决定因素一起答",
        "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        [
            "如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。",
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。",
        ],
        ["用户：我已经把旧贷款做了直接合并。"],
        "把我合并后能走哪些按收入还款计划，以及决定因素，一次说完整。",
        "根据当前知识片段，把相关贷款合并为直接合并贷款后，可以在按收入还款计划下偿还；可能适用的计划包括REPAYE、PAYE或ICR，具体取决于您合并后的贷款类型。",
        "complete_options_and_condition",
    ),
    make_case(
        15,
        "completion_precision",
        "教材保障与助学金发放完整回答",
        "Receiving Financial Aid | Federal Student Aid#1_0",
        [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。",
            "您有资格获得助学金发放，即在学期开始前10天进行助学金支付。",
        ],
        ["用户：我担心开学那段时间买教材的钱和教材拿到的时间。"],
        "请把教材和助学金这两件事都说完整，不要只说一半。",
        "根据当前知识片段，学校必须确保您在学期第七天前获得教材和学习用品；如果您符合条件，助学金最早可能在学期开始前10天发放。",
        "complete_two_part_answer",
    ),
    make_case(
        16,
        "completion_precision",
        "TPD减免结果覆盖贷款和TEACH义务",
        "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        [
            "如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。",
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款（FFEL）项目贷款、以及/或联邦佩金斯贷款，或完成TEACH奖学金的服务义务。",
        ],
        ["用户：我在确认TPD减免到底能免除哪些义务。"],
        "别只说贷款，也把TEACH那部分一起说全。",
        "根据当前知识片段，如果您符合TPD减免条件，TPD减免可以免除您偿还相关联邦学生贷款的义务，也可以免除您完成TEACH奖学金服务义务。",
        "complete_scope_answer",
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
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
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
        "# Studentaid Round4 Booster 样本草案",
        "",
        "## 目标",
        "",
        "针对 round3 held-out 仍然暴露的问题，继续补一轮更聚焦的 `studentaid` booster：",
        "",
        "- 修“最早/最晚、不是……但仍然……”这类方向性关系",
        "- 修“主结论说了，但次级关键信息漏掉了”这类完整性问题",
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
            "- 不把 held-out 题原封不动混回训练集",
            "- 专门围绕 directionality 和 completion 两类问题补“兄弟样本”",
            "- 每条仍保持 grounded，只基于知识片段组织回答",
            "- 每条都直接导出为 `messages` 训练格式",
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
            "- 原训练集（到 round3 为止）：`208`",
            f"- 本次 booster：`{len(cases)}`",
            f"- 合并后总样本：`{merged_count}`",
            "",
            "## 下一步建议",
            "",
            "1. 直接用这份合并集跑 `studentaid` 第四轮 LoRA。",
            "2. 训练后固定用 held-out v1 比较 `round3 / round4` 的变化。",
            "3. 如果多片段方向性和完整性都更稳，再考虑扩第二个 domain。",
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
