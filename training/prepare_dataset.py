"""Prepare a reproducible English-Vietnamese chat dataset for Module 2 QLoRA."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape


DEFAULT_DATASET = "Helsinki-NLP/opus-100"
DEFAULT_CONFIG = "en-vi"
DEFAULT_SEED = 42
TRAIN_SIZE = 2_500
TEST_SIZE = 200

def _module2_system_prompt() -> str:
    """Read the canonical inference system prompt to prevent train/serve drift."""
    source_path = Path(__file__).parents[1] / "backend" / "app" / "services" / "translation.py"
    module = ast.parse(source_path.read_text(encoding="utf-8"))
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "SYSTEM_PROMPT"
            for target in node.targets
        ):
            prompt = ast.literal_eval(node.value)
            if isinstance(prompt, str):
                return prompt
    raise RuntimeError(f"Could not find SYSTEM_PROMPT in {source_path}")


SYSTEM_PROMPT = _module2_system_prompt()

# A compact, illustrative context scaffold. The examples are guidance rather
# than mandatory lexical substitutions, so they do not corrupt unrelated pairs.
CONTEXT_TEMPLATE = """Quy tắc xưng hô: giữ cách xưng hô tự nhiên theo quan hệ và sắc thái trong đoạn; nếu chưa đủ dữ kiện, ưu tiên đại từ trung tính phù hợp ngữ cảnh, không tự suy diễn giới tính hay quan hệ.
Quy tắc tên riêng: giữ nguyên chính tả tên người và địa danh; không tự phiên âm.
Quy tắc thuật ngữ mẫu (chỉ áp dụng khi đúng nghĩa trong ngữ cảnh): “the old house” → “căn nhà cũ”; “moonlight” → “ánh trăng”.
Ưu tiên văn phong văn học tiếng Việt tự nhiên, nhất quán; không dịch máy móc từng từ."""


def _extract_pair(example: dict[str, Any]) -> tuple[str, str] | None:
    """Normalize common Hugging Face translation dataset schemas."""
    translation = example.get("translation")
    if isinstance(translation, dict):
        source = translation.get("en") or translation.get("english")
        target = translation.get("vi") or translation.get("vietnamese")
    else:
        source = example.get("en") or example.get("source") or example.get("english")
        target = example.get("vi") or example.get("target") or example.get("vietnamese")
    if not isinstance(source, str) or not isinstance(target, str):
        return None
    source, target = source.strip(), target.strip()
    if not source or not target:
        return None
    return source, target


def _record(source: str, target: str) -> dict[str, Any]:
    user_content = (
        "Book ID: 0\nChapter number: 0\n"
        "<context>\n"
        "[Book-level context — applies across the book]\n"
        f"{CONTEXT_TEMPLATE}\n"
        "[Chapter-level context — overrides or specializes book-level context]\n"
        "(none)\n</context>\n"
        "<previous_translation>\n(none — first chunk)\n</previous_translation>\n"
        f"<source_text>\n{escape(source)}\n</source_text>\n\n"
        "Chỉ xuất nội dung bản dịch tiếng Việt tương ứng với <source_text>, "
        "không tiêu đề, không lời bình:"
    )
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": target},
        ],
        # Explicit fields make the files convenient for evaluation and other
        # instruction-tuning tools while preserving the canonical chat format.
        "context": CONTEXT_TEMPLATE,
        "source": source,
        "target": target,
    }


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET, help="Hugging Face dataset ID")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="Dataset configuration/split pair")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent / "data")
    args = parser.parse_args()

    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise SystemExit("Missing dependency: install with `pip install datasets`") from exc

    # Stream and shuffle a large buffer so we only download the selected rows,
    # not the full parallel corpus. Partition once to keep train/test disjoint.
    dataset = load_dataset(args.dataset, args.config, split="train", streaming=True)
    dataset = dataset.shuffle(seed=args.seed, buffer_size=100_000)
    required = TRAIN_SIZE + TEST_SIZE
    pairs = []
    for row in dataset:
        pair = _extract_pair(row)
        if pair:
            pairs.append(pair)
        if len(pairs) == required:
            break
    if len(pairs) < required:
        raise SystemExit(f"Dataset only yielded {len(pairs)} valid pairs; {required} are required.")
    train_pairs = pairs[:TRAIN_SIZE]
    test_pairs = pairs[TRAIN_SIZE:required]

    _write_jsonl(args.output_dir / "train.jsonl", [_record(*pair) for pair in train_pairs])
    _write_jsonl(args.output_dir / "test.jsonl", [_record(*pair) for pair in test_pairs])
    print(f"Wrote {len(train_pairs)} train and {len(test_pairs)} test pairs to {args.output_dir}")


if __name__ == "__main__":
    main()
