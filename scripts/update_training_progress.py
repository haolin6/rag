import argparse
import json
import re
from datetime import date
from pathlib import Path


LATEST_START = "<!-- latest-summary:start -->"
LATEST_END = "<!-- latest-summary:end -->"
EXPERIMENTS_START = "<!-- experiments:start -->"
EXPERIMENTS_END = "<!-- experiments:end -->"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def load_json(path: Path) -> dict:
    return json.loads(read_text(path))


def parse_simple_yaml(path: Path) -> dict:
    data = {}
    for raw_line in read_text(path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("###"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1]
        data[key] = value
    return data


def parse_dataset_summary(path: Path) -> dict:
    info = {}
    patterns = {
        "domain": r"- domain:\s*`([^`]+)`",
        "source_documents": r"- source documents:\s*`([^`]+)`",
        "source_dialogues": r"- source dialogues:\s*`([^`]+)`",
        "knowledge_fragments": r"- exported knowledge fragments:\s*`([^`]+)`",
        "grounded_samples": r"- exported grounded samples:\s*`([^`]+)`",
    }
    text = read_text(path)
    for key, pattern in patterns.items():
        match = re.search(pattern, text)
        if match:
            info[key] = match.group(1)
    return info


def extract_section(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s+|\Z)",
        re.MULTILINE,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def extract_overall_judgement(validation_text: str) -> str:
    marker = "整体判断："
    if marker not in validation_text:
        summary = extract_section(validation_text, "总结结论")
        return summary.splitlines()[0].strip() if summary else ""

    tail = validation_text.split(marker, 1)[1].strip()
    for line in tail.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def extract_next_steps(validation_text: str) -> list[str]:
    section = extract_section(validation_text, "下一步建议")
    steps = []
    last_index = -1
    for line in section.splitlines():
        stripped = line.strip()
        if re.match(r"^\d+\.\s+", stripped):
            steps.append(stripped)
            last_index = len(steps) - 1
            continue
        if stripped.startswith("- ") and last_index >= 0:
            steps[last_index] = f"{steps[last_index]} {' '.join([stripped])}"
    return steps


def parse_eval_history(trainer_state: dict) -> list[tuple[int, float]]:
    history = []
    for item in trainer_state.get("log_history", []):
        if "eval_loss" in item and "step" in item:
            history.append((int(item["step"]), float(item["eval_loss"])))
    return history


def replace_region(text: str, start_marker: str, end_marker: str, body: str) -> str:
    pattern = re.compile(
        rf"{re.escape(start_marker)}[\s\S]*?{re.escape(end_marker)}",
        re.MULTILINE,
    )
    replacement = f"{start_marker}\n{body}\n{end_marker}"
    if pattern.search(text):
        return pattern.sub(lambda _: replacement, text, count=1)
    return f"{text.rstrip()}\n\n{replacement}\n"


def default_report() -> str:
    return (
        "# 训练进度总览\n\n"
        "这份文档按时间记录关键训练实验，方便持续查看当前模型训练进度、效果变化和下一步计划。\n\n"
        f"{LATEST_START}\n"
        "_暂无训练记录。_\n"
        f"{LATEST_END}\n\n"
        "## 实验记录\n\n"
        f"{EXPERIMENTS_START}\n"
        f"{EXPERIMENTS_END}\n"
    )


def build_latest_summary(
    run_date: str,
    title: str,
    dataset_info: dict,
    train_results: dict,
    eval_results: dict,
    judgement: str,
    detailed_report: str,
) -> str:
    domain = dataset_info.get("domain", "unknown")
    grounded = dataset_info.get("grounded_samples", "unknown")
    lines = [
        f"- 最新实验：`{run_date}` / **{title}**",
        f"- 范围：domain=`{domain}`，grounded 样本=`{grounded}`",
        f"- 指标：train_loss=`{train_results.get('train_loss', 'n/a')}`，eval_loss=`{eval_results.get('eval_loss', 'n/a')}`，epoch=`{train_results.get('epoch', 'n/a')}`",
    ]
    if judgement:
        lines.append(f"- 判断：{judgement}")
    if detailed_report:
        lines.append(f"- 详细报告：`{detailed_report}`")
    return "\n".join(lines)


def build_experiment_block(
    experiment_id: str,
    run_date: str,
    title: str,
    config: dict,
    dataset_info: dict,
    train_results: dict,
    eval_results: dict,
    trainer_state: dict,
    judgement: str,
    next_steps: list[str],
    paths: dict,
) -> str:
    eval_history = parse_eval_history(trainer_state)
    history_lines = []
    for step, eval_loss in eval_history:
        history_lines.append(f"- step `{step}`: eval_loss=`{eval_loss}`")
    history_text = "\n".join(history_lines) if history_lines else "- 无中间 eval 记录"

    scope_lines = [
        f"- domain: `{dataset_info.get('domain', 'unknown')}`",
        f"- source documents: `{dataset_info.get('source_documents', 'unknown')}`",
        f"- source dialogues: `{dataset_info.get('source_dialogues', 'unknown')}`",
        f"- exported knowledge fragments: `{dataset_info.get('knowledge_fragments', 'unknown')}`",
        f"- grounded samples used for SFT: `{dataset_info.get('grounded_samples', config.get('max_samples', 'unknown'))}`",
    ]

    config_lines = [
        f"- base model: `{config.get('model_name_or_path', 'unknown')}`",
        f"- output dir: `{config.get('output_dir', 'unknown')}`",
        f"- finetuning_type: `{config.get('finetuning_type', 'unknown')}`",
        f"- lora_rank: `{config.get('lora_rank', 'unknown')}`",
        f"- lora_alpha: `{config.get('lora_alpha', 'unknown')}`",
        f"- lora_target: `{config.get('lora_target', 'unknown')}`",
        f"- learning_rate: `{config.get('learning_rate', 'unknown')}`",
        f"- num_train_epochs: `{config.get('num_train_epochs', 'unknown')}`",
        f"- per_device_train_batch_size: `{config.get('per_device_train_batch_size', 'unknown')}`",
        f"- gradient_accumulation_steps: `{config.get('gradient_accumulation_steps', 'unknown')}`",
        f"- val_size: `{config.get('val_size', 'unknown')}`",
        f"- bf16: `{config.get('bf16', 'unknown')}`",
    ]

    result_lines = [
        f"- epoch: `{train_results.get('epoch', 'n/a')}`",
        f"- global_step: `{trainer_state.get('global_step', 'n/a')}`",
        f"- train_loss: `{train_results.get('train_loss', 'n/a')}`",
        f"- eval_loss: `{eval_results.get('eval_loss', 'n/a')}`",
        f"- train_runtime: `{train_results.get('train_runtime', 'n/a')}s`",
        f"- eval_runtime: `{eval_results.get('eval_runtime', 'n/a')}s`",
        f"- train_steps_per_second: `{train_results.get('train_steps_per_second', 'n/a')}`",
    ]

    file_lines = [
        f"- config: `{paths['config']}`",
        f"- dataset summary: `{paths['dataset_summary']}`",
        f"- train results: `{paths['train_results']}`",
        f"- eval results: `{paths['eval_results']}`",
        f"- trainer state: `{paths['trainer_state']}`",
    ]
    if paths.get("validation_report"):
        file_lines.append(f"- validation report: `{paths['validation_report']}`")
    if paths.get("detailed_report"):
        file_lines.append(f"- detailed report: `{paths['detailed_report']}`")

    next_step_lines = next_steps if next_steps else ["1. 暂无自动提取到的下一步建议。"]

    return "\n".join(
        [
            f"<!-- experiment:{experiment_id}:start -->",
            f"### {run_date} | {title}",
            "",
            "#### 训练范围",
            *scope_lines,
            "",
            "#### 关键参数",
            *config_lines,
            "",
            "#### 训练结果",
            *result_lines,
            "",
            "#### Eval 趋势",
            history_text,
            "",
            "#### 结果判断",
            f"- {judgement or '本次未自动提取到判断，请结合详细报告人工补充。'}",
            "",
            "#### 下一步",
            *next_step_lines,
            "",
            "#### 相关文件",
            *file_lines,
            f"<!-- experiment:{experiment_id}:end -->",
        ]
    )


def upsert_experiment(report_text: str, experiment_id: str, experiment_block: str) -> str:
    exp_start = f"<!-- experiment:{experiment_id}:start -->"
    exp_end = f"<!-- experiment:{experiment_id}:end -->"
    experiments_region_pattern = re.compile(
        rf"{re.escape(EXPERIMENTS_START)}([\s\S]*?){re.escape(EXPERIMENTS_END)}",
        re.MULTILINE,
    )
    match = experiments_region_pattern.search(report_text)
    current = match.group(1).strip() if match else ""

    existing_pattern = re.compile(
        rf"{re.escape(exp_start)}[\s\S]*?{re.escape(exp_end)}",
        re.MULTILINE,
    )
    if existing_pattern.search(current):
        updated = existing_pattern.sub(lambda _: experiment_block, current, count=1)
    else:
        updated = experiment_block if not current else f"{experiment_block}\n\n{current}"

    return replace_region(report_text, EXPERIMENTS_START, EXPERIMENTS_END, updated)


def main() -> None:
    parser = argparse.ArgumentParser(description="Update rolling training progress markdown.")
    parser.add_argument("--report-path", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--experiment-title", required=True)
    parser.add_argument("--train-config", required=True)
    parser.add_argument("--dataset-summary", required=True)
    parser.add_argument("--train-results", required=True)
    parser.add_argument("--eval-results", required=True)
    parser.add_argument("--trainer-state", required=True)
    parser.add_argument("--validation-report")
    parser.add_argument("--detailed-report")
    parser.add_argument("--domain")
    parser.add_argument("--source-documents")
    parser.add_argument("--source-dialogues")
    parser.add_argument("--knowledge-fragments")
    parser.add_argument("--grounded-samples")
    parser.add_argument("--run-date", default=str(date.today()))
    args = parser.parse_args()

    report_path = Path(args.report_path)
    config_path = Path(args.train_config)
    dataset_summary_path = Path(args.dataset_summary)
    train_results_path = Path(args.train_results)
    eval_results_path = Path(args.eval_results)
    trainer_state_path = Path(args.trainer_state)
    validation_report_path = Path(args.validation_report) if args.validation_report else None
    detailed_report_path = Path(args.detailed_report) if args.detailed_report else None

    config = parse_simple_yaml(config_path)
    dataset_info = parse_dataset_summary(dataset_summary_path)
    overrides = {
        "domain": args.domain,
        "source_documents": args.source_documents,
        "source_dialogues": args.source_dialogues,
        "knowledge_fragments": args.knowledge_fragments,
        "grounded_samples": args.grounded_samples,
    }
    for key, value in overrides.items():
        if value is not None:
            dataset_info[key] = value
    train_results = load_json(train_results_path)
    eval_results = load_json(eval_results_path)
    trainer_state = load_json(trainer_state_path)

    validation_text = read_text(validation_report_path) if validation_report_path and validation_report_path.exists() else ""
    judgement = extract_overall_judgement(validation_text)
    next_steps = extract_next_steps(validation_text)

    report_text = read_text(report_path) if report_path.exists() else default_report()

    latest_summary = build_latest_summary(
        run_date=args.run_date,
        title=args.experiment_title,
        dataset_info=dataset_info,
        train_results=train_results,
        eval_results=eval_results,
        judgement=judgement,
        detailed_report=str(detailed_report_path) if detailed_report_path else "",
    )
    report_text = replace_region(report_text, LATEST_START, LATEST_END, latest_summary)

    experiment_block = build_experiment_block(
        experiment_id=args.experiment_id,
        run_date=args.run_date,
        title=args.experiment_title,
        config=config,
        dataset_info=dataset_info,
        train_results=train_results,
        eval_results=eval_results,
        trainer_state=trainer_state,
        judgement=judgement,
        next_steps=next_steps,
        paths={
            "config": str(config_path),
            "dataset_summary": str(dataset_summary_path),
            "train_results": str(train_results_path),
            "eval_results": str(eval_results_path),
            "trainer_state": str(trainer_state_path),
            "validation_report": str(validation_report_path) if validation_report_path else "",
            "detailed_report": str(detailed_report_path) if detailed_report_path else "",
        },
    )
    report_text = upsert_experiment(report_text, args.experiment_id, experiment_block)
    write_text(report_path, report_text)
    print(report_path)


if __name__ == "__main__":
    main()
