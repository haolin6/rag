import argparse
import json
from collections import OrderedDict
from pathlib import Path


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def flatten_dialogues(dial_data: dict, domain: str) -> list[dict]:
    domain_docs = dial_data.get(domain, {})
    dialogues: list[dict] = []
    for doc_id, dialogue_list in domain_docs.items():
        for dialogue in dialogue_list:
            dialogues.append(dialogue)
    dialogues.sort(key=lambda item: (len(item.get("turns", [])), item.get("dial_id", "")), reverse=True)
    return dialogues


def dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(OrderedDict.fromkeys(items))


def collect_samples(
    doc_data: dict,
    dialogues: list[dict],
    domain: str,
    max_knowledge: int,
    max_samples: int,
) -> tuple[list[dict], list[dict]]:
    knowledge_entries: OrderedDict[str, dict] = OrderedDict()
    sft_samples: list[dict] = []

    for dialogue in dialogues:
        doc_id = dialogue["doc_id"]
        doc = doc_data[domain][doc_id]
        raw_spans = doc["spans"]
        span_values = raw_spans.values() if isinstance(raw_spans, dict) else raw_spans
        span_map = {span["id_sp"]: span for span in span_values}
        turns = dialogue.get("turns", [])

        for idx, turn in enumerate(turns):
            if turn.get("role") != "agent":
                continue

            references = turn.get("references") or []
            if not references:
                continue

            prior_turns = turns[:idx]
            if not prior_turns:
                continue

            span_ids = dedupe_preserve_order(
                ref["sp_id"] for ref in references if ref.get("sp_id") in span_map
            )
            if not span_ids:
                continue

            grounding_spans = []
            for sp_id in span_ids:
                span = span_map[sp_id]
                grounding_spans.append(
                    {
                        "sp_id": sp_id,
                        "tag": span.get("tag", ""),
                        "title": span.get("title", ""),
                        "parent_titles": span.get("parent_titles", ""),
                        "text_sp": span.get("text_sp", "").strip(),
                    }
                )
                if sp_id not in knowledge_entries and len(knowledge_entries) < max_knowledge:
                    knowledge_entries[sp_id] = {
                        "source_dataset": "IBM/doc2dial",
                        "domain": domain,
                        "doc_id": doc_id,
                        "doc_title": doc.get("title", ""),
                        "sp_id": sp_id,
                        "tag": span.get("tag", ""),
                        "title": span.get("title", ""),
                        "parent_titles": span.get("parent_titles", ""),
                        "text_sp": span.get("text_sp", "").strip(),
                    }

            last_user_utterance = ""
            for previous in reversed(prior_turns):
                if previous.get("role") == "user":
                    last_user_utterance = previous.get("utterance", "").strip()
                    break

            sft_samples.append(
                {
                    "id": f"doc2dial_{domain}_{dialogue['dial_id']}_{turn['turn_id']}",
                    "source_dataset": "IBM/doc2dial",
                    "source_split": "train",
                    "domain": domain,
                    "doc_id": doc_id,
                    "doc_title": doc.get("title", ""),
                    "dial_id": dialogue["dial_id"],
                    "turn_id": turn["turn_id"],
                    "user_query": last_user_utterance,
                    "dialog_history": [
                        {"role": item["role"], "utterance": item["utterance"].strip()}
                        for item in prior_turns
                    ],
                    "grounding_span_ids": span_ids,
                    "grounding_spans": grounding_spans,
                    "response": turn.get("utterance", "").strip(),
                }
            )

            if len(sft_samples) >= max_samples and len(knowledge_entries) >= max_knowledge:
                return list(knowledge_entries.values()), sft_samples[:max_samples]

    return list(knowledge_entries.values()), sft_samples[:max_samples]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_summary(path: Path, summary: dict) -> None:
    lines = [
        "# Doc2Dial Seed Summary",
        "",
        f"- domain: `{summary['domain']}`",
        f"- source documents: `{summary['document_count']}`",
        f"- source dialogues: `{summary['dialogue_count']}`",
        f"- exported knowledge fragments: `{summary['knowledge_count']}`",
        f"- exported grounded samples: `{summary['sample_count']}`",
        "",
        "## Outputs",
        "",
        f"- knowledge: `{summary['knowledge_path']}`",
        f"- grounded samples: `{summary['samples_path']}`",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a small Day 4 seed set from Doc2Dial.")
    parser.add_argument("--domain", default="studentaid", help="Doc2Dial domain to extract.")
    parser.add_argument(
        "--raw-dir",
        default="data/raw/doc2dial",
        help="Directory containing doc2dial_doc.json and dialogue files.",
    )
    parser.add_argument(
        "--max-knowledge",
        type=int,
        default=80,
        help="Maximum number of knowledge fragments to export.",
    )
    parser.add_argument(
        "--max-samples",
        type=int,
        default=160,
        help="Maximum number of grounded dialogue samples to export.",
    )
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    doc_path = raw_dir / "doc2dial_doc.json"
    dial_path = raw_dir / "doc2dial_dial_train.json"

    if not doc_path.exists() or not dial_path.exists():
        raise FileNotFoundError("Doc2Dial raw JSON files are missing from the expected raw directory.")

    doc_data = load_json(doc_path)["doc_data"]
    dial_data = load_json(dial_path)["dial_data"]

    if args.domain not in doc_data or args.domain not in dial_data:
        raise ValueError(f"Unknown domain: {args.domain}")

    dialogues = flatten_dialogues(dial_data, args.domain)
    knowledge_entries, sft_samples = collect_samples(
        doc_data=doc_data,
        dialogues=dialogues,
        domain=args.domain,
        max_knowledge=args.max_knowledge,
        max_samples=args.max_samples,
    )

    knowledge_path = Path(f"data/processed/knowledge/knowledge_doc2dial_{args.domain}.jsonl")
    samples_path = Path(f"data/processed/sft/sft_grounded_doc2dial_{args.domain}.jsonl")
    summary_path = Path(f"reports/doc2dial_{args.domain}_summary.md")

    write_jsonl(knowledge_path, knowledge_entries)
    write_jsonl(samples_path, sft_samples)
    write_summary(
        summary_path,
        {
            "domain": args.domain,
            "document_count": len(doc_data[args.domain]),
            "dialogue_count": len(dialogues),
            "knowledge_count": len(knowledge_entries),
            "sample_count": len(sft_samples),
            "knowledge_path": knowledge_path.as_posix(),
            "samples_path": samples_path.as_posix(),
        },
    )

    print(f"domain={args.domain}")
    print(f"knowledge_count={len(knowledge_entries)}")
    print(f"sample_count={len(sft_samples)}")
    print(f"knowledge_path={knowledge_path}")
    print(f"samples_path={samples_path}")
    print(f"summary_path={summary_path}")


if __name__ == "__main__":
    main()
