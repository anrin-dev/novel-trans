"""Render train/val JSONL rows into exact chat-format JSONL for Phase 4 QLoRA.

Uses the single shared renderer from backend/app/services/context.py so that
training, evaluation, and runtime prompts match character-for-character.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.context import (  # noqa: E402
    SHARED_TRANSLATION_SYSTEM_PROMPT,
    SPEAKER_TAG_RE,
    build_context_prompt,
)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: row must be a JSON object")
            rows.append(row)
    return rows


def render_user_prompt(row: dict[str, Any]) -> str:
    context = row.get("context", {})
    if not isinstance(context, dict):
        raise ValueError(f"Row {row.get('id')!r}: context must be an object")
    return build_context_prompt(
        row["source"],
        register=row["register"],
        characters=context.get("characters"),
        address=context.get("address"),
        terms=context.get("terms"),
        previous=context.get("previous"),
    )


def validate_training_row(row: dict[str, Any], *, index: int) -> None:
    row_id = row.get("id", f"<row {index}>")
    if row.get("split") == "test":
        raise ValueError(
            f"Row {row_id!r} has split='test'. Refusing to include held-out test data in training."
        )
    for field in ("source", "target"):
        val = row.get(field)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Row {row_id!r}: {field!r} must be a non-empty string")
    if SPEAKER_TAG_RE.search(row["target"]):
        raise ValueError(
            f"Row {row_id!r}: target must not contain a speaker tag [A>B]"
        )


def to_chat_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "type": row.get("type"),
        "register": row.get("register"),
        "pair_id": row.get("pair_id"),
        "tagged": bool(row.get("tagged")),
        "messages": [
            {"role": "system", "content": SHARED_TRANSLATION_SYSTEM_PROMPT},
            {"role": "user", "content": render_user_prompt(row)},
            {"role": "assistant", "content": row["target"].strip()},
        ],
    }


def split_train_val(
    rows: list[dict[str, Any]],
    *,
    val_rows_input: list[dict[str, Any]] | None = None,
    val_ratio: float = 0.0,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    if val_rows_input is not None:
        return rows, val_rows_input, "explicit_val_file"

    has_val = any(row.get("split") == "val" for row in rows)
    if has_val:
        train = [row for row in rows if row.get("split") != "val"]
        val = [row for row in rows if row.get("split") == "val"]
        return train, val, "split_field"

    if val_ratio <= 0.0:
        raise ValueError(
            "No validation rows found. Pass --val-input, include split='val' rows, "
            "or set --val-ratio (e.g. 0.2) for a pilot dry run."
        )

    # Group by pair_id so both halves of a contrast pair stay in the same split.
    groups: dict[str, list[dict[str, Any]]] = {}
    for idx, row in enumerate(rows):
        key = row.get("pair_id") or f"__single_{idx}"
        groups.setdefault(str(key), []).append(row)

    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    target_val = max(1, round(len(rows) * val_ratio))
    train: list[dict[str, Any]] = []
    val: list[dict[str, Any]] = []
    for key in keys:
        if len(val) < target_val and (len(rows) - len(val) - len(groups[key])) >= 1:
            val.extend(groups[key])
        else:
            train.extend(groups[key])
    if not train or not val:
        raise ValueError("Dataset is too small to split into non-empty train and val sets")
    return train, val, f"grouped_val_ratio_{val_ratio}"


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "count": len(rows),
        "registers": dict(sorted(Counter(r.get("register") for r in rows).items())),
        "types": dict(sorted(Counter(r.get("type") for r in rows).items())),
        "tagged": sum(bool(r.get("tagged")) for r in rows),
    }


def prepare_chat_dataset(
    input_paths: list[Path],
    *,
    val_input: Path | None = None,
    out_dir: Path,
    val_ratio: float = 0.0,
    seed: int = 42,
    make_zip: bool = True,
) -> dict[str, Any]:
    raw_rows: list[dict[str, Any]] = []
    for path in input_paths:
        raw_rows.extend(read_jsonl(path))
    for idx, row in enumerate(raw_rows, start=1):
        validate_training_row(row, index=idx)

    val_rows_input: list[dict[str, Any]] | None = None
    if val_input is not None:
        val_rows_input = read_jsonl(val_input)
        for idx, row in enumerate(val_rows_input, start=1):
            validate_training_row(row, index=idx)

    train_rows, val_rows, split_mode = split_train_val(
        raw_rows,
        val_rows_input=val_rows_input,
        val_ratio=val_ratio,
        seed=seed,
    )

    train_records = [to_chat_record(row) for row in train_rows]
    val_records = [to_chat_record(row) for row in val_rows]

    out_dir.mkdir(parents=True, exist_ok=True)
    train_path = out_dir / "train_chat.jsonl"
    val_path = out_dir / "val_chat.jsonl"
    meta_path = out_dir / "meta.json"
    write_jsonl(train_path, train_records)
    write_jsonl(val_path, val_records)

    meta = {
        "system_prompt": SHARED_TRANSLATION_SYSTEM_PROMPT,
        "system_prompt_sha256": hashlib.sha256(
            SHARED_TRANSLATION_SYSTEM_PROMPT.encode("utf-8")
        ).hexdigest(),
        "split_mode": split_mode,
        "seed": seed,
        "inputs": [str(p) for p in input_paths],
        "val_input": str(val_input) if val_input else None,
        "train": summarize_rows(train_rows),
        "val": summarize_rows(val_rows),
        "dry_run_warning": len(train_rows) < 100,
    }
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    if make_zip:
        zip_path = out_dir.parent / f"{out_dir.name}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in (train_path, val_path, meta_path):
                zf.write(item, item.name)
        meta["zip_path"] = str(zip_path)

    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        dest="inputs",
        action="append",
        required=True,
        type=Path,
        help="Input JSONL file (repeatable). Must not contain split='test' rows.",
    )
    parser.add_argument(
        "--val-input",
        type=Path,
        default=None,
        help="Optional separate validation JSONL file.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("data/train/phase4"),
        help="Output directory for train_chat.jsonl, val_chat.jsonl, meta.json.",
    )
    parser.add_argument(
        "--val-ratio",
        type=float,
        default=0.0,
        help="Grouped pair-preserving val split ratio (useful for pilot dry runs).",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-zip", action="store_true")
    args = parser.parse_args(argv)

    meta = prepare_chat_dataset(
        args.inputs,
        val_input=args.val_input,
        out_dir=args.out_dir,
        val_ratio=args.val_ratio,
        seed=args.seed,
        make_zip=not args.no_zip,
    )
    print(
        f"Prepared train={meta['train']['count']} val={meta['val']['count']} "
        f"({meta['split_mode']}) -> {args.out_dir}"
    )
    if meta.get("zip_path"):
        print(f"Bundle: {meta['zip_path']}")
    if meta["dry_run_warning"]:
        print("Note: <100 train rows (pilot/dry-run size).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
