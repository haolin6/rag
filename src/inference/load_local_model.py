import argparse
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate that a local Hugging Face model loads.")
    parser.add_argument(
        "--model-path",
        default="models/Qwen3-4B-Instruct-2507",
        help="Local path to the downloaded model directory.",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=32,
        help="Generation length for the smoke test.",
    )
    parser.add_argument(
        "--cpu-only",
        action="store_true",
        help="Force CPU loading when GPU validation is not desired.",
    )
    args = parser.parse_args()

    model_path = Path(args.model_path)
    if not model_path.exists():
        raise FileNotFoundError(f"Model path does not exist: {model_path}")

    tokenizer = AutoTokenizer.from_pretrained(model_path)

    model_kwargs = {"trust_remote_code": True}
    if args.cpu_only:
        model_kwargs["device_map"] = None
        model_kwargs["torch_dtype"] = torch.float32
    else:
        model_kwargs["device_map"] = "auto"
        model_kwargs["torch_dtype"] = "auto"

    model = AutoModelForCausalLM.from_pretrained(model_path, **model_kwargs)

    prompt = "你是一个客服型对话助手。请用一句话说明你已成功加载。"
    inputs = tokenizer(prompt, return_tensors="pt")
    if not args.cpu_only and torch.cuda.is_available():
        inputs = {key: value.to(model.device) for key, value in inputs.items()}

    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=args.max_new_tokens)

    text = tokenizer.decode(outputs[0], skip_special_tokens=True)
    print("Model loaded successfully.")
    print(text)


if __name__ == "__main__":
    main()
