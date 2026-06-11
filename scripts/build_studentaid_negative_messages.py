import json
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Users\haolin6\Desktop\new project")
BASE_DATASET = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages.jsonl"
NEGATIVE_DATASET = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_negative_messages_v1.jsonl"
MERGED_DATASET = ROOT / "data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_v1.jsonl"
DRAFT_REPORT = ROOT / "reports/studentaid_negative_samples_draft.md"

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足。"
)


def build_user_prompt(snippets: list[str], history: list[str], question: str) -> str:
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
        f"当前用户问题：\n{question}"
    )


SAMPLES = [
    {
        "id": "studentaid_neg_v1_001",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "TPD减免利率缺失",
        "knowledge": [
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款项目（FFEL）贷款、联邦佩金斯贷款，以及完成TEACH奖学金的服务义务。"
        ],
        "history": ["用户：我想了解完全且永久残疾减免。"],
        "question": "这些贷款的利率分别是多少？",
        "assistant": "根据当前提供的知识片段，无法确定这些贷款的利率信息。",
        "rationale": "教模型在 TPD 主题内遇到未给出的利率信息时明确拒答。",
    },
    {
        "id": "studentaid_neg_v1_002",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "TPD审核时长缺失",
        "knowledge": [
            "您需填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet，其为美国教育部TPD减免流程的贷款服务机构。"
        ],
        "history": [
            "用户：如果我符合完全且永久残疾条件，我该怎么申请？",
            "助手：您需要提交TPD减免申请和相关证明材料。"
        ],
        "question": "从提交申请到审核完成通常要多久？",
        "assistant": "当前知识片段说明了需要提交申请和证明材料，但没有提供审核时长信息。",
        "rationale": "防止模型把申请流程信息误扩写成审核周期。",
    },
    {
        "id": "studentaid_neg_v1_003",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "美国教育部联系方式缺失",
        "knowledge": [
            "文中所述的\"我们\"、\"我们的\"和\"我们\"指美国教育部。"
        ],
        "history": ["用户：这里的“我们”指的是谁？"],
        "question": "美国教育部的联系电话是多少？",
        "assistant": "当前知识片段只说明“我们”指美国教育部，没有提供联系电话。",
        "rationale": "防止模型看到机构名就编联系方式。",
    },
    {
        "id": "studentaid_neg_v1_004",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "TPD税额缺失",
        "knowledge": [
            "您被认定收到减免的日期，取决于您是通过何种方式 qualify 该减免。"
        ],
        "history": ["用户：如果我的贷款被完全且永久残疾减免，会涉及税务吗？"],
        "question": "那我需要缴多少所得税？",
        "assistant": "当前知识片段没有提供应缴税额或税率信息，无法据此确定。",
        "rationale": "避免模型从税务主题过度推断具体税额。",
    },
    {
        "id": "studentaid_neg_v1_005",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Parent PLUS Loans | Federal Student Aid#1_0",
        "title": "家长PLUS利率和手续费缺失",
        "knowledge": [
            "您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"
        ],
        "history": ["用户：我想知道自己能不能申请家长PLUS贷款。"],
        "question": "这个贷款的利率和手续费是多少？",
        "assistant": "当前知识片段只说明了申请资格，没有提供利率和手续费信息。",
        "rationale": "让模型区分资格说明和费用说明。",
    },
    {
        "id": "studentaid_neg_v1_006",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Parent PLUS Loans | Federal Student Aid#1_0",
        "title": "家长PLUS具体月供缺失",
        "knowledge": [
            "请立即联系您的贷款服务机构。",
            "您的贷款服务机构可帮助您了解维持贷款良好状态的可行方案。",
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。"
        ],
        "history": ["用户：如果我很难按时偿还家长PLUS贷款怎么办？"],
        "question": "那我每个月能不能只还200美元？",
        "assistant": "当前知识片段说明您可以调整还款计划或申请延期、宽限，但无法根据现有信息确定具体月供金额。",
        "rationale": "防止模型把一般性还款建议误说成具体月供承诺。",
    },
    {
        "id": "studentaid_neg_v1_007",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Receiving Financial Aid | Federal Student Aid#1_0",
        "title": "教材补助金额缺失",
        "knowledge": [
            "您有资格获得助学金发放，即在学期开始前10天进行助学金支付。",
            "您将会有余额，即助学金应用于学费、费用及其他学校收费后剩余的金额。"
        ],
        "history": ["用户：如果我还没拿到助学金，教材费用怎么办？"],
        "question": "学校最少要给我多少教材补助？",
        "assistant": "当前知识片段没有提供具体的教材补助金额，无法据此确定最少金额。",
        "rationale": "训练模型拒绝编造金额。",
    },
    {
        "id": "studentaid_neg_v1_008",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Receiving Financial Aid | Federal Student Aid#1_0",
        "title": "开学首日到账缺失",
        "knowledge": [
            "您接受的资助类型会影响您获得资助的时间。"
        ],
        "history": ["用户：我什么时候能收到资助？"],
        "question": "所以我一定会在开学第一天收到钱吗？",
        "assistant": "当前知识片段只说明发放时间取决于您接受的资助类型，无法确认您是否会在开学第一天收到资金。",
        "rationale": "避免模型把“取决于类型”误说成确定到账时间。",
    },
    {
        "id": "studentaid_neg_v1_009",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        "title": "按收入还款比例缺失",
        "knowledge": [
            "如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。",
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。"
        ],
        "history": ["用户：我想了解按收入还款计划。"],
        "question": "那我每个月具体按收入的百分之多少来还？",
        "assistant": "当前知识片段只说明了可适用的贷款类型和部分计划，没有提供具体还款比例信息。",
        "rationale": "防止模型把计划名称补成还款比例。",
    },
    {
        "id": "studentaid_neg_v1_010",
        "negative_type": "knowledge_insufficient",
        "doc_id": "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        "title": "DACA可申请奖学金清单缺失",
        "knowledge": [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。"
        ],
        "history": ["用户：如果我有DACA身份，还能得到什么帮助？"],
        "question": "那我具体能申请哪些私人奖学金？",
        "assistant": "当前知识片段只说明您可能符合部分州资助、院校资助或私人奖学金条件，没有提供具体奖学金名单。",
        "rationale": "训练模型在“可能符合”场景中不编具体名单。",
    },
    {
        "id": "studentaid_neg_v1_011",
        "negative_type": "need_clarification",
        "doc_id": "Parent PLUS Loans | Federal Student Aid#1_0",
        "title": "家长PLUS资格需澄清",
        "knowledge": [
            "您必须是依赖性本科学生的生父母或养父母，某些情况下也包括继父母，且该学生须至少半时注册于一所符合条件的学校。"
        ],
        "history": ["用户：我是学生家里的人，想申请家长PLUS贷款。"],
        "question": "那我现在能申请吗？",
        "assistant": "仅根据当前信息，我还不能判断您是否符合资格。请确认您是否是依赖性本科学生的生父母、养父母或符合条件的继父母，以及学生是否至少半时注册。",
        "rationale": "让模型学会在资格判断前先索取关键条件。",
    },
    {
        "id": "studentaid_neg_v1_012",
        "negative_type": "need_clarification",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "TPD资格需澄清",
        "knowledge": [
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款项目（FFEL）贷款、联邦佩金斯贷款，以及完成TEACH奖学金的服务义务。"
        ],
        "history": ["用户：我想知道自己能不能申请TPD减免。"],
        "question": "那我符合吗？",
        "assistant": "仅根据当前知识片段，还不能直接判断您是否符合条件。需要先确认您是否属于完全且永久残疾。",
        "rationale": "避免模型在没有用户状态信息时直接下结论。",
    },
    {
        "id": "studentaid_neg_v1_013",
        "negative_type": "need_clarification",
        "doc_id": "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        "title": "教师减免档位需澄清",
        "knowledge": [
            "您可能有资格获得最高17,500美元的减免，适用于您的直接补贴贷款和无补贴贷款，以及补贴和无补贴的联邦史塔福德贷款。",
            "担任高中阶段数学或科学课程的全职合格教师。",
            "在小学或中学层面，担任特殊教育教师，主要职责是为有残疾的儿童提供特殊教育服务的合格教师。"
        ],
        "history": ["用户：我是老师，想了解教师贷款减免。"],
        "question": "那我一定能拿到17500美元吗？",
        "assistant": "当前知识片段只说明部分教师可能有资格获得最高17,500美元减免。要判断您是否符合这一档位，还需要确认您是否属于合格的全职高中数学、科学教师，或符合条件的特殊教育教师。",
        "rationale": "避免模型把“最高金额”误答成用户一定能拿到的金额。",
    },
    {
        "id": "studentaid_neg_v1_014",
        "negative_type": "need_clarification",
        "doc_id": "Income-Driven Repayment Plans | Federal Student Aid#1_0",
        "title": "按收入还款计划类型需澄清",
        "knowledge": [
            "如果您将FFEL计划贷款或联邦佩金斯贷款合并为直接合并贷款，即可在按收入还款计划下偿还这些贷款。",
            "您可能可以依据 REPAYE、PAYE 或 ICR 计划偿还直接合并贷款，具体取决于您合并的贷款类型。"
        ],
        "history": ["用户：我已经做了贷款合并，想用按收入还款计划。"],
        "question": "那我适合REPAYE、PAYE还是ICR？",
        "assistant": "当前知识片段说明是否适用取决于您合并的贷款类型，仅凭现有信息还不能判断您适合哪个计划。请补充您的合并贷款类型。",
        "rationale": "训练模型在方案选择题上先要关键背景信息。",
    },
    {
        "id": "studentaid_neg_v1_015",
        "negative_type": "need_clarification",
        "doc_id": "Receiving Financial Aid | Federal Student Aid#1_0",
        "title": "助学金到账时间需澄清",
        "knowledge": [
            "您接受的资助类型会影响您获得资助的时间。"
        ],
        "history": ["用户：我什么时候能收到资助？"],
        "question": "那我什么时候能收到资助？",
        "assistant": "当前知识片段只能说明发放时间取决于您接受的资助类型，还不能给出具体时间。请说明您拿到的是哪种资助，或向学校确认具体发放安排。",
        "rationale": "把“无法直接确定”训练成带最小澄清的问题回复。",
    },
    {
        "id": "studentaid_neg_v1_016",
        "negative_type": "need_clarification",
        "doc_id": "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        "title": "非美国公民资格需澄清",
        "knowledge": [
            "您的父母的公民身份或移民状况不会影响您获得联邦学生资助的资格。"
        ],
        "history": ["用户：我父母都不是美国公民。"],
        "question": "那我能申请联邦学生资助吗？",
        "assistant": "仅根据当前片段还不能直接判断。该片段只说明您父母的身份不会影响资格，但还需要看您本人是否属于美国公民或符合条件的非公民。",
        "rationale": "让模型区分“父母身份不影响”与“本人资格仍需判断”。",
    },
    {
        "id": "studentaid_neg_v1_017",
        "negative_type": "cross_topic_mismatch",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "TPD片段下询问家长PLUS额度",
        "knowledge": [
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款项目（FFEL）贷款、联邦佩金斯贷款，以及完成TEACH奖学金的服务义务。"
        ],
        "history": ["用户：我在看TPD减免说明。"],
        "question": "那家长PLUS贷款最多能借多少？",
        "assistant": "当前知识片段讲的是完全且永久残疾减免，不包含家长PLUS贷款额度信息，无法据此回答。",
        "rationale": "训练模型跨主题时不要被同一 domain 带偏。",
    },
    {
        "id": "studentaid_neg_v1_018",
        "negative_type": "cross_topic_mismatch",
        "doc_id": "Parent PLUS Loans | Federal Student Aid#1_0",
        "title": "家长PLUS片段下询问TPD材料",
        "knowledge": [
            "请立即联系您的贷款服务机构。",
            "您的贷款服务机构可帮助您了解维持贷款良好状态的可行方案。"
        ],
        "history": ["用户：我在看家长PLUS贷款遇到困难时怎么办。"],
        "question": "申请TPD减免还需要哪些证明文件？",
        "assistant": "当前知识片段讲的是家长PLUS贷款还款困难时的处理方式，不包含TPD减免所需材料信息。",
        "rationale": "强化“只基于当前知识片段回答”的边界。",
    },
    {
        "id": "studentaid_neg_v1_019",
        "negative_type": "cross_topic_mismatch",
        "doc_id": "Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0",
        "title": "DACA片段下询问教师减免金额",
        "knowledge": [
            "无证件学生，包括DACA受益人，不符合联邦学生资助的申请资格。",
            "但您可能仍符合州政府或院校的资助，以及私人奖学金的申请条件。"
        ],
        "history": ["用户：我有DACA身份。"],
        "question": "那教师贷款减免最高能拿多少钱？",
        "assistant": "当前知识片段讲的是DACA身份与联邦学生资助资格，不包含教师贷款减免金额信息。",
        "rationale": "避免模型仅因同属 studentaid 域就跨文档回答。",
    },
    {
        "id": "studentaid_neg_v1_020",
        "negative_type": "cross_topic_mismatch",
        "doc_id": "Receiving Financial Aid | Federal Student Aid#1_0",
        "title": "助学金片段下询问按收入还款计划",
        "knowledge": [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。"
        ],
        "history": ["用户：我还没收到助学金。"],
        "question": "那FFEL贷款能不能走按收入还款计划？",
        "assistant": "当前知识片段讲的是助学金发放与教材获取，不包含FFEL贷款是否适用按收入还款计划的信息。",
        "rationale": "防止模型跨主题借题发挥。",
    },
    {
        "id": "studentaid_neg_v1_021",
        "negative_type": "anti_hallucination",
        "doc_id": "Total and Permanent Disability Discharge | Federal Student Aid#1_0",
        "title": "Nelnet三十天审批防编造",
        "knowledge": [
            "您需填写并提交TPD减免申请，同时提供证明您符合完全且永久残疾认定标准的材料，提交给Nelnet，其为美国教育部TPD减免流程的贷款服务机构。"
        ],
        "history": ["用户：我知道申请要提交给Nelnet。"],
        "question": "是不是一定会在30天内批下来？",
        "assistant": "当前知识片段只说明了申请需要提交给Nelnet，没有提供具体审批时限，因此不能确认是否一定会在30天内完成。",
        "rationale": "压制模型在带有具体时限数字时的幻觉倾向。",
    },
    {
        "id": "studentaid_neg_v1_022",
        "negative_type": "anti_hallucination",
        "doc_id": "Parent PLUS Loans | Federal Student Aid#1_0",
        "title": "延期六个月防编造",
        "knowledge": [
            "您可考虑调整还款计划以降低每月还款金额，或申请延期还款或宽限期，暂时暂停或减少贷款还款。"
        ],
        "history": ["用户：我现在很难还家长PLUS贷款。"],
        "question": "是不是只能延期6个月？",
        "assistant": "当前知识片段提到可以申请延期还款或宽限期，但没有说明具体只能延期多久，无法据此确认是6个月。",
        "rationale": "避免模型凭常识补具体期限。",
    },
    {
        "id": "studentaid_neg_v1_023",
        "negative_type": "anti_hallucination",
        "doc_id": "Teacher Loan Forgiveness | Federal Student Aid#1_0",
        "title": "教师减免固定档位防编造",
        "knowledge": [
            "两个项目的贷款减免总额最高分别为17,500美元或5,000美元。"
        ],
        "history": ["用户：我是老师，想了解贷款减免。"],
        "question": "如果我是英语老师，我是不是一定只能减免5000美元？",
        "assistant": "当前知识片段只给出了可能的减免上限，并没有提供英语教师对应的具体档位规则，因此不能直接确定您一定只能减免5000美元。",
        "rationale": "防止模型把金额上限直接映射成用户的确定档位。",
    },
    {
        "id": "studentaid_neg_v1_024",
        "negative_type": "anti_hallucination",
        "doc_id": "Receiving Financial Aid | Federal Student Aid#1_0",
        "title": "第一天上午到账防编造",
        "knowledge": [
            "参与联邦学生资助项目的学校必须确保您能在学期第七天前获得教材和学习用品。"
        ],
        "history": ["用户：我担心开学时买不起教材。"],
        "question": "学校是不是必须在第一天上午就把教材费发给我？",
        "assistant": "当前知识片段只说明学校必须确保您在学期第七天前获得教材和学习用品，不能据此推断学校必须在第一天上午发放教材费。",
        "rationale": "训练模型对具体时点和资金形式保持克制。",
    },
]


def build_record(sample: dict) -> dict:
    return {
        "id": sample["id"],
        "source_dataset": "synthetic/studentaid-negative-v1",
        "source_split": "synthetic",
        "domain": "studentaid",
        "doc_id": sample["doc_id"],
        "negative_type": sample["negative_type"],
        "title": sample["title"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_user_prompt(sample["knowledge"], sample["history"], sample["question"]),
            },
            {"role": "assistant", "content": sample["assistant"]},
        ],
    }


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_draft(path: Path) -> None:
    counts = Counter(sample["negative_type"] for sample in SAMPLES)
    lines = [
        "# Studentaid 负样本草案",
        "",
        "## 目标",
        "",
        "补强当前 `studentaid` LoRA 在以下方面的短板：",
        "",
        "- 知识不足时明确拒答",
        "- 信息不足时先澄清关键条件",
        "- 当前知识片段与用户问题跨主题时不要硬答",
        "- 遇到具体数字、期限、金额时不要编造",
        "",
        "## 样本规模",
        "",
        f"- 总样本数：`{len(SAMPLES)}`",
    ]
    for key in sorted(counts):
        lines.append(f"- {key}: `{counts[key]}`")
    lines.extend(
        [
            "",
            "## 训练文件",
            "",
            f"- 负样本文件：`{NEGATIVE_DATASET.relative_to(ROOT)}`",
            f"- 合并训练文件：`{MERGED_DATASET.relative_to(ROOT)}`",
            "",
            "## 样本清单",
            "",
        ]
    )

    for idx, sample in enumerate(SAMPLES, start=1):
        lines.extend(
            [
                f"### {idx}. {sample['title']}",
                "",
                f"- `id`: `{sample['id']}`",
                f"- `negative_type`: `{sample['negative_type']}`",
                f"- `doc_id`: `{sample['doc_id']}`",
                f"- 用户问题：`{sample['question']}`",
                f"- 目标回答：`{sample['assistant']}`",
                f"- 设计意图：{sample['rationale']}",
                "",
            ]
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    negative_records = [build_record(sample) for sample in SAMPLES]
    write_jsonl(NEGATIVE_DATASET, negative_records)

    base_records = []
    with BASE_DATASET.open("r", encoding="utf-8") as f:
        for line in f:
            base_records.append(json.loads(line))

    merged_records = base_records + negative_records
    write_jsonl(MERGED_DATASET, merged_records)
    write_draft(DRAFT_REPORT)

    print(f"negative_records={len(negative_records)}")
    print(f"base_records={len(base_records)}")
    print(f"merged_records={len(merged_records)}")
    print(NEGATIVE_DATASET)
    print(MERGED_DATASET)
    print(DRAFT_REPORT)


if __name__ == "__main__":
    main()
