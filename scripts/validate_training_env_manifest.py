"""Validate the planned LlamaFactory training environment manifest."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml


def _load_manifest(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("Manifest must parse to a mapping.")
    return data


def _flatten_pip_entries(dependencies: list[Any]) -> list[str]:
    entries: list[str] = []
    for dependency in dependencies:
        if isinstance(dependency, dict) and "pip" in dependency:
            pip_entries = dependency["pip"]
            if isinstance(pip_entries, list):
                entries.extend(str(item) for item in pip_entries)
    return entries


def validate(path: Path) -> dict[str, Any]:
    data = _load_manifest(path)
    dependencies = data.get("dependencies", [])
    if not isinstance(dependencies, list):
        dependencies = []

    dependency_strings = [str(item) for item in dependencies if not isinstance(item, dict)]
    pip_entries = _flatten_pip_entries(dependencies)
    python_specs = [item for item in dependency_strings if item.startswith("python=")]
    python_ok = any(spec.startswith("python=3.11") or spec.startswith("python=3.12") for spec in python_specs)
    has_pip = "pip" in dependency_strings
    has_editable_llamafactory = any("./repos/LlamaFactory" in item and "-e" in item for item in pip_entries)
    has_cuda_torch_index = any("download.pytorch.org/whl/cu130" in item for item in pip_entries)
    required_cuda_pins = ["torch", "torchvision", "torchaudio"]
    present_cuda_pins = {
        package: any(item.startswith(f"{package}==") and "+cu" in item for item in pip_entries)
        for package in required_cuda_pins
    }
    has_cuda_torch_pin = present_cuda_pins["torch"]
    has_required_cuda_pins = all(present_cuda_pins.values())
    required_training_pins = ["transformers", "datasets", "accelerate", "peft", "trl"]
    present_training_pins = {
        package: any(item.startswith(f"{package}==") for item in pip_entries)
        for package in required_training_pins
    }
    has_required_training_pins = all(present_training_pins.values())
    name_ok = data.get("name") == "llamafactory-train"
    passed = (
        name_ok
        and python_ok
        and has_pip
        and has_editable_llamafactory
        and has_cuda_torch_index
        and has_required_cuda_pins
        and has_required_training_pins
    )
    return {
        "generated_date": date.today().isoformat(),
        "manifest": str(path),
        "name": data.get("name"),
        "name_ok": name_ok,
        "python_specs": python_specs,
        "python_ok": python_ok,
        "has_pip": has_pip,
        "pip_entries": pip_entries,
        "has_editable_llamafactory": has_editable_llamafactory,
        "has_cuda_torch_index": has_cuda_torch_index,
        "has_cuda_torch_pin": has_cuda_torch_pin,
        "required_cuda_pins": required_cuda_pins,
        "present_cuda_pins": present_cuda_pins,
        "has_required_cuda_pins": has_required_cuda_pins,
        "required_training_pins": required_training_pins,
        "present_training_pins": present_training_pins,
        "has_required_training_pins": has_required_training_pins,
        "passed": passed,
        "status": "manifest_shape_passed" if passed else "manifest_shape_failed",
        "claim_boundary": (
            "This validates manifest shape and declared CUDA torch target only; "
            "it does not create the environment, prove the installed env matches the manifest, or run training."
        ),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory Training Env Manifest Check",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Manifest: `{payload['manifest']}`",
        f"Status: `{payload['status']}`",
        "",
        "## Checks",
        "",
        "| Check | Value |",
        "| --- | --- |",
        f"| `name` | `{payload['name']}` |",
        f"| `name_ok` | `{payload['name_ok']}` |",
        f"| `python_specs` | `{payload['python_specs']}` |",
        f"| `python_ok` | `{payload['python_ok']}` |",
        f"| `has_pip` | `{payload['has_pip']}` |",
        f"| `has_editable_llamafactory` | `{payload['has_editable_llamafactory']}` |",
        f"| `has_cuda_torch_index` | `{payload['has_cuda_torch_index']}` |",
        f"| `has_cuda_torch_pin` | `{payload['has_cuda_torch_pin']}` |",
        f"| `has_required_cuda_pins` | `{payload['has_required_cuda_pins']}` |",
        f"| `has_required_training_pins` | `{payload['has_required_training_pins']}` |",
        "",
        "## Pip Entries",
        "",
    ]
    lines.extend(f"- `{entry}`" for entry in payload["pip_entries"])
    lines.extend(
        [
            "",
            "## Claim Boundary",
            "",
            payload["claim_boundary"],
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = validate(Path(args.manifest))
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")
    raise SystemExit(0 if payload["passed"] else 1)


if __name__ == "__main__":
    main()
