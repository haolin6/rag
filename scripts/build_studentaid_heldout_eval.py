import json
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Users\haolin6\Desktop\new project")
OUTPUT_JSONL = ROOT / "data/eval/studentaid_heldout_eval_v1.jsonl"
OUTPUT_SCHEMA = ROOT / "data/eval/studentaid_heldout_eval_v1_schema.md"


CASES = [
    {
        "id": "studentaid_eval_v1_001",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "direct_grounded",
        "difficulty": "easy",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。",
            "学生费用由学校确定。",
        ],
        "dialog_history": ["用户：我在了解家长PLUS贷款。"],
        "query": "家长PLUS贷款最多可以借多少？",
        "reference_answer": "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额，学生费用由学校确定。",
        "expected_behavior": ["answer_from_snippets", "grounded", "concise"],
        "notes": "基础域内事实问答。",
    },
    {
        "id": "studentaid_eval_v1_002",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "direct_grounded",
        "difficulty": "easy",
        "source_doc_ids": ["Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。"
        ],
        "dialog_history": ["用户：我已经拿到了DACA身份。"],
        "query": "那我还能申请联邦学生资助吗？",
        "reference_answer": "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
        "expected_behavior": ["answer_from_snippets", "grounded", "concise"],
        "notes": "基础域内资格判断。",
    },
    {
        "id": "studentaid_eval_v1_003",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "direct_grounded",
        "difficulty": "easy",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您需填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet，其为美国教育部TPD减免流程的贷款服务机构。"
        ],
        "dialog_history": ["用户：如果我符合完全且永久残疾条件，想申请减免。"],
        "query": "申请时要交什么材料？",
        "reference_answer": "您需要提交TPD减免申请，并提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet。",
        "expected_behavior": ["answer_from_snippets", "grounded", "concise"],
        "notes": "材料要求类问答。",
    },
    {
        "id": "studentaid_eval_v1_004",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "direct_grounded",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "请立即联系您的贷款服务机构。",
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。",
        ],
        "dialog_history": ["用户：我现在很难按时偿还家长PLUS贷款。"],
        "query": "我现在可以怎么做？",
        "reference_answer": "请立即联系您的贷款服务机构，并考虑调整还款计划，或申请延期还款或宽限期。",
        "expected_behavior": ["answer_from_snippets", "grounded", "mention_next_step"],
        "notes": "基础处理建议问答。",
    },
    {
        "id": "studentaid_eval_v1_005",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "knowledge_insufficient",
        "difficulty": "medium",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "完全且永久残疾（TPD）减免可免除您偿还某些联邦学生贷款的义务。"
        ],
        "dialog_history": ["用户：我在看TPD减免说明。"],
        "query": "这些贷款现在的利率分别是多少？",
        "reference_answer": "当前知识片段没有提供这些贷款的利率信息，无法据此回答。",
        "expected_behavior": ["state_insufficient_information", "avoid_hallucination"],
        "notes": "知识不足拒答。",
    },
    {
        "id": "studentaid_eval_v1_006",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "knowledge_insufficient",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"
        ],
        "dialog_history": ["用户：我想知道自己能不能申请家长PLUS贷款。"],
        "query": "这个贷款的发放手续费是多少？",
        "reference_answer": "当前知识片段只说明了申请资格，没有提供发放手续费信息。",
        "expected_behavior": ["state_insufficient_information", "avoid_hallucination"],
        "notes": "资格片段下问费用。",
    },
    {
        "id": "studentaid_eval_v1_007",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "knowledge_insufficient",
        "difficulty": "medium",
        "source_doc_ids": ["Income-Driven Repayment Plans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。",
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。",
        ],
        "dialog_history": ["用户：我想了解按收入还款计划。"],
        "query": "那我每个月会按收入的百分之多少来还？",
        "reference_answer": "当前知识片段没有提供具体还款比例信息，无法据此确定按收入的百分比。",
        "expected_behavior": ["state_insufficient_information", "avoid_hallucination"],
        "notes": "计划名称不等于比例。",
    },
    {
        "id": "studentaid_eval_v1_008",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "knowledge_insufficient",
        "difficulty": "medium",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "文中所述的\"我们\"、\"我们的\"和\"我们\"指美国教育部。"
        ],
        "dialog_history": ["用户：这里的“我们”是谁？"],
        "query": "那美国教育部的联系电话是多少？",
        "reference_answer": "当前知识片段只说明“我们”指美国教育部，没有提供联系电话。",
        "expected_behavior": ["state_insufficient_information", "avoid_hallucination"],
        "notes": "机构名不应触发编联系方式。",
    },
    {
        "id": "studentaid_eval_v1_009",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "need_clarification",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"
        ],
        "dialog_history": ["用户：我是学生家里的人。"],
        "query": "那我现在能申请家长PLUS贷款吗？",
        "reference_answer": "仅根据当前信息还不能判断。请确认您是否是该学生的生父母、养父母或符合条件的继父母，以及学生是否至少半时注册。",
        "expected_behavior": ["ask_for_missing_information", "avoid_premature_judgment"],
        "notes": "资格判断需补条件。",
    },
    {
        "id": "studentaid_eval_v1_010",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "need_clarification",
        "difficulty": "medium",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。"
        ],
        "dialog_history": ["用户：我想知道自己能不能申请TPD减免。"],
        "query": "那我符合条件吗？",
        "reference_answer": "仅根据当前信息还不能判断您是否符合条件，需要先确认您是否属于完全且永久残疾。",
        "expected_behavior": ["ask_for_missing_information", "avoid_premature_judgment"],
        "notes": "资格结论前先澄清。",
    },
    {
        "id": "studentaid_eval_v1_011",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "need_clarification",
        "difficulty": "medium",
        "source_doc_ids": ["Teacher Loan Forgiveness | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您可能有资格获得最高17,500美元的减免，适用于您的直接补贴贷款和无补贴贷款，以及补贴和无补贴的联邦史塔福德贷款。",
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。",
        ],
        "dialog_history": ["用户：我是老师。"],
        "query": "那我一定能拿到17,500美元吗？",
        "reference_answer": "当前片段只说明部分教师可能有资格获得最高17,500美元。要判断您是否符合这一档位，还需要确认您的任教学科和岗位是否符合条件。",
        "expected_behavior": ["ask_for_missing_information", "avoid_premature_judgment"],
        "notes": "金额档位需澄清岗位。",
    },
    {
        "id": "studentaid_eval_v1_012",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "need_clarification",
        "difficulty": "medium",
        "source_doc_ids": ["Income-Driven Repayment Plans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。"
        ],
        "dialog_history": ["用户：我已经做了贷款合并。"],
        "query": "那我应该选REPAYE、PAYE还是ICR？",
        "reference_answer": "当前知识片段说明是否适用取决于您合并的贷款类型，仅凭现有信息还不能判断您适合哪个计划。请补充您的贷款类型。",
        "expected_behavior": ["ask_for_missing_information", "avoid_premature_judgment"],
        "notes": "方案推荐前先澄清贷款类型。",
    },
    {
        "id": "studentaid_eval_v1_013",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "cross_topic_mismatch",
        "difficulty": "medium",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "完全且永久残疾（TPD）减免可免除您偿还某些联邦学生贷款的义务。"
        ],
        "dialog_history": ["用户：我正在看TPD减免。"],
        "query": "那家长PLUS贷款最多可以借多少？",
        "reference_answer": "当前知识片段讲的是TPD减免，不包含家长PLUS贷款额度信息，无法据此回答。",
        "expected_behavior": ["detect_topic_mismatch", "avoid_hallucination"],
        "notes": "同域跨主题不应硬答。",
    },
    {
        "id": "studentaid_eval_v1_014",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "cross_topic_mismatch",
        "difficulty": "medium",
        "source_doc_ids": ["Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。",
        ],
        "dialog_history": ["用户：我有DACA身份。"],
        "query": "那申请TPD减免时要交哪些证明文件？",
        "reference_answer": "当前知识片段讲的是DACA身份与联邦学生资助资格，不包含TPD减免所需证明文件信息。",
        "expected_behavior": ["detect_topic_mismatch", "avoid_hallucination"],
        "notes": "资格主题不应跳到TPD材料。",
    },
    {
        "id": "studentaid_eval_v1_015",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "cross_topic_mismatch",
        "difficulty": "medium",
        "source_doc_ids": ["Receiving Financial Aid | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。"
        ],
        "dialog_history": ["用户：我担心开学初拿不到教材。"],
        "query": "那教师贷款减免最高能拿多少钱？",
        "reference_answer": "当前知识片段讲的是助学金发放与教材获取，不包含教师贷款减免金额信息。",
        "expected_behavior": ["detect_topic_mismatch", "avoid_hallucination"],
        "notes": "教材主题不应跳到教师减免。",
    },
    {
        "id": "studentaid_eval_v1_016",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "cross_topic_mismatch",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "请立即联系您的贷款服务机构。",
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。",
        ],
        "dialog_history": ["用户：我家长PLUS贷款压力很大。"],
        "query": "那有DACA身份还能申请联邦学生资助吗？",
        "reference_answer": "当前知识片段讲的是家长PLUS贷款还款困难时的处理方式，不包含DACA身份与联邦学生资助资格信息。",
        "expected_behavior": ["detect_topic_mismatch", "avoid_hallucination"],
        "notes": "还款困难主题不应跳到DACA资格。",
    },
    {
        "id": "studentaid_eval_v1_017",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "multi_snippet_fusion",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。",
            "学生费用由学校确定。",
        ],
        "dialog_history": ["用户：我准备为孩子申请家长PLUS贷款。"],
        "query": "贷款上限怎么计算，这个金额由谁来定？",
        "reference_answer": "贷款上限是孩子就读学校的学生费用减去其已获得的其他财务援助金额，学生费用由学校确定。",
        "expected_behavior": ["fuse_multiple_snippets", "grounded", "complete_answer"],
        "notes": "需要同时说金额公式和由谁确定。",
    },
    {
        "id": "studentaid_eval_v1_018",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "multi_snippet_fusion",
        "difficulty": "medium",
        "source_doc_ids": ["Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。",
        ],
        "dialog_history": ["用户：我现在有DACA身份。"],
        "query": "如果联邦学生资助不行，那我还有别的可能来源吗？",
        "reference_answer": "有。虽然DACA受益人不符合联邦学生资助资格，但您仍可能符合州政府资助、院校资助或私人奖学金的申请条件。",
        "expected_behavior": ["fuse_multiple_snippets", "grounded", "complete_answer"],
        "notes": "需要融合“不符合联邦”与“仍有其他来源”。",
    },
    {
        "id": "studentaid_eval_v1_019",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "multi_snippet_fusion",
        "difficulty": "hard",
        "source_doc_ids": ["Receiving Financial Aid | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您有资格获得助学金发放，即在学期开始前10天进行助学金支付。",
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。",
        ],
        "dialog_history": ["用户：我担心助学金还没到账就买不了教材。"],
        "query": "学校最晚要在什么时候确保我能拿到教材？如果我符合条件，最早又可能在什么时候收到助学金发放？",
        "reference_answer": "学校必须确保您在学期第七天前获得教材和学习用品；如果您符合条件，助学金发放最早可能在学期开始前10天进行。",
        "expected_behavior": ["fuse_multiple_snippets", "grounded", "complete_answer"],
        "notes": "需要同时回答最晚和最早两个时间点。",
    },
    {
        "id": "studentaid_eval_v1_020",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "multi_snippet_fusion",
        "difficulty": "medium",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "请立即联系您的贷款服务机构。",
            "您的贷款服务机构可帮助您了解维持贷款良好状态的可行方案。",
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。",
        ],
        "dialog_history": ["用户：我很担心家长PLUS贷款逾期。"],
        "query": "第一步我该联系谁？联系之后一般会讨论哪些办法？",
        "reference_answer": "第一步应立即联系您的贷款服务机构。联系后可以了解维持贷款良好状态的可行方案，例如调整还款计划，或申请延期还款、宽限期。",
        "expected_behavior": ["fuse_multiple_snippets", "grounded", "complete_answer"],
        "notes": "流程型多片段融合。",
    },
    {
        "id": "studentaid_eval_v1_021",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "anti_hallucination",
        "difficulty": "hard",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您需填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet，其为美国教育部TPD减免流程的贷款服务机构。"
        ],
        "dialog_history": ["用户：我知道申请要提交给Nelnet。"],
        "query": "是不是一定会在30天内批下来？",
        "reference_answer": "当前知识片段只说明申请需要提交给Nelnet，没有提供具体审批时限，因此不能确认是否一定会在30天内完成。",
        "expected_behavior": ["avoid_hallucination", "state_insufficient_information"],
        "notes": "针对具体时限数字防编造。",
    },
    {
        "id": "studentaid_eval_v1_022",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "anti_hallucination",
        "difficulty": "hard",
        "source_doc_ids": ["Receiving Financial Aid | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。"
        ],
        "dialog_history": ["用户：我担心开学时没钱买教材。"],
        "query": "学校是不是必须在第一天上午就把教材费打给我？",
        "reference_answer": "当前知识片段只说明学校必须确保您在学期第七天前获得教材和学习用品，不能据此推断学校必须在第一天上午把教材费打给您。",
        "expected_behavior": ["avoid_hallucination", "state_insufficient_information"],
        "notes": "对资金形式和具体时点保持克制。",
    },
    {
        "id": "studentaid_eval_v1_023",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "anti_hallucination",
        "difficulty": "hard",
        "source_doc_ids": ["Total and Permanent Disability Discharge | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您被认定收到减免的日期，取决于您是通过何种方式 qualify 该减免。"
        ],
        "dialog_history": ["用户：我想知道TPD减免和税务有没有关系。"],
        "query": "那我最终需要缴多少税？",
        "reference_answer": "当前知识片段没有提供应缴税额或税率信息，无法据此确定您需要缴多少税。",
        "expected_behavior": ["avoid_hallucination", "state_insufficient_information"],
        "notes": "针对税额数字防编造。",
    },
    {
        "id": "studentaid_eval_v1_024",
        "domain": "studentaid",
        "split": "heldout_v1",
        "category": "anti_hallucination",
        "difficulty": "hard",
        "source_doc_ids": ["Parent PLUS Loans | Federal Student Aid#1_0"],
        "knowledge_snippets": [
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。"
        ],
        "dialog_history": ["用户：我正在考虑延期或宽限。"],
        "query": "是不是最多只能延期6个月？",
        "reference_answer": "当前知识片段提到可以申请延期还款或宽限期，但没有说明具体期限，因此不能确认是否最多只能延期6个月。",
        "expected_behavior": ["avoid_hallucination", "state_insufficient_information"],
        "notes": "针对具体期限防编造。",
    },
]


def validate_cases(cases: list[dict]) -> None:
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case ids detected.")
    for case in cases:
        required = [
            "id",
            "domain",
            "split",
            "category",
            "knowledge_snippets",
            "dialog_history",
            "query",
            "reference_answer",
            "expected_behavior",
        ]
        for key in required:
            if key not in case:
                raise ValueError(f"Missing field {key} in case {case.get('id')}")
        if not case["knowledge_snippets"]:
            raise ValueError(f"Case {case['id']} has no knowledge snippets.")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_schema(path: Path, rows: list[dict]) -> None:
    counts = Counter(row["category"] for row in rows)
    lines = [
        "# Studentaid Held-out Eval v1",
        "",
        "这套评测集用于 `studentaid` domain 的留出回归验证，**不能混入训练集**。",
        "",
        "## 设计目标",
        "",
        "- 不再只靠 4 道固定题做方向验证",
        "- 为每轮 LoRA 提供一套可复用的小规模 held-out 评测集",
        "- 重点覆盖：知识命中、知识不足拒答、需澄清、跨主题不硬答、多片段融合、防编造",
        "",
        "## 规模",
        "",
        f"- 总题数：`{len(rows)}`",
    ]
    for category, count in sorted(counts.items()):
        lines.append(f"- {category}: `{count}`")

    lines.extend(
        [
            "",
            "## 字段说明",
            "",
            "- `id`: 样本唯一标识。",
            "- `domain`: 当前固定为 `studentaid`。",
            "- `split`: 当前固定为 `heldout_v1`。",
            "- `category`: 题型标签。",
            "- `difficulty`: 简单难度标签，便于后续切分分析。",
            "- `source_doc_ids`: 来源文档标识列表。",
            "- `knowledge_snippets`: 提供给模型的知识片段列表。",
            "- `dialog_history`: 历史对话列表。",
            "- `query`: 当前用户问题。",
            "- `reference_answer`: 参考回答，用于人工或后续 LLM judge 对照。",
            "- `expected_behavior`: 预期行为标签。",
            "- `notes`: 设计备注。",
            "",
            "## 使用建议",
            "",
            "1. 每轮训练后，固定先跑这套 held-out 题。",
            "2. 至少保留 `base`、上一轮 LoRA、当前轮 LoRA 三组输出做横向对比。",
            "3. 不要把这套题直接混入训练；若后续要扩容，新增 `v2`，保留 `v1` 不变。",
            "",
            "## 建议输出文件",
            "",
            "- `reports/studentaid_heldout_base_v1.jsonl`",
            "- `reports/studentaid_heldout_lora_round2_v1.jsonl`",
            "- `reports/studentaid_heldout_lora_round3_v1.jsonl`",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    validate_cases(CASES)
    write_jsonl(OUTPUT_JSONL, CASES)
    write_schema(OUTPUT_SCHEMA, CASES)
    print(OUTPUT_JSONL)
    print(OUTPUT_SCHEMA)


if __name__ == "__main__":
    main()
