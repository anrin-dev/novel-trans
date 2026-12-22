#!/usr/bin/env python3
"""Build genre-ready train/validation/test chat JSONL from raw translation pairs."""

from __future__ import annotations

import argparse
import ast
import csv
import json
import random
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
NO_PREVIOUS = "(none — first chunk)"
TERM_PATTERN = re.compile(
    r"(?<!\w)(?:[A-Z][A-Za-z0-9'’.-]*)(?:\s+[A-Z][A-Za-z0-9'’.-]*)*(?!\w)"
)
EN_PRONOUNS = {
    "first person": {"i", "me", "my", "mine", "myself"},
    "second person": {"you", "your", "yours", "yourself", "yourselves"},
}
VI_PRONOUNS = {
    "first person": ("bổn tọa", "chúng ta", "chúng tôi", "tao", "mình", "tôi", "ta", "em", "anh", "con", "cháu"),
    "second person": ("các ngươi", "ngươi", "cậu", "bạn", "mày", "em", "anh", "chị", "con", "cháu"),
}
COMMON_CAPITALIZED = {"a", "an", "the", "i"}


def _system_prompt() -> str:
    prompt_path = ROOT / "backend" / "app" / "services" / "translation.py"
    module = ast.parse(prompt_path.read_text(encoding="utf-8"))
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "SYSTEM_PROMPT"
            for target in node.targets
        ):
            prompt = ast.literal_eval(node.value)
            if isinstance(prompt, str):
                return prompt
    raise RuntimeError(f"SYSTEM_PROMPT not found in {prompt_path}")


SYSTEM_PROMPT = _system_prompt()


def _pair(row: dict[str, Any]) -> tuple[str, str] | None:
    values = {str(key).casefold(): value for key, value in row.items()}
    translation = values.get("translation")
    if isinstance(translation, dict):
        source = translation.get("en") or translation.get("english")
        target = translation.get("vi") or translation.get("vietnamese")
    else:
        source = (
            values.get("source")
            or values.get("source_text")
            or values.get("en")
            or values.get("english")
        )
        target = (
            values.get("target")
            or values.get("target_text")
            or values.get("vi")
            or values.get("vietnamese")
        )
    if not isinstance(source, str) or not isinstance(target, str):
        return None
    source, target = source.strip(), target.strip()
    return (source, target) if source and target else None


def _field(row: dict[str, Any], name: str, default: Any = None) -> Any:
    return next(
        (value for key, value in row.items() if str(key).casefold() == name.casefold()),
        default,
    )


def _metadata_items(value: Any) -> list[Any]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [{"source": key, "target": item} for key, item in value.items()]
    if isinstance(value, str):
        try:
            return _metadata_items(json.loads(value))
        except json.JSONDecodeError:
            return [item.strip() for item in re.split(r"[;|]", value) if item.strip()]
    return []


def _mappings(value: Any) -> list[dict[str, str]]:
    result = []
    for item in _metadata_items(value):
        source = target = None
        if isinstance(item, dict):
            source = item.get("source") or item.get("from") or item.get("en")
            target = item.get("target") or item.get("to") or item.get("vi")
        elif isinstance(item, str):
            parts = re.split(r"\s*(?:=>|->|→|=)\s*", item, maxsplit=1)
            if len(parts) == 2:
                source, target = parts
        if (
            isinstance(source, str)
            and isinstance(target, str)
            and source.strip()
            and target.strip()
        ):
            mapping = {"source": source.strip(), "target": target.strip()}
            if mapping not in result:
                result.append(mapping)
    return result


def _contains(text: str, phrase: str) -> bool:
    return bool(
        re.search(
            rf"(?<!\w){re.escape(phrase)}(?!\w)",
            text,
            flags=re.IGNORECASE,
        )
    )


def _extract_glossary(source: str, target: str, row: dict[str, Any]) -> list[dict[str, str]]:
    annotated = _mappings(_field(row, "glossary"))
    if annotated:
        return annotated

    extracted = []
    for match in TERM_PATTERN.finditer(source):
        term = match.group(0).strip()
        if term.casefold() in COMMON_CAPITALIZED or not _contains(target, term):
            continue
        if len(term.split()) == 1 and match.start() == 0:
            continue
        mapping = {"source": term, "target": term}
        if mapping not in extracted:
            extracted.append(mapping)
    return extracted


def _extract_pronouns(source: str, target: str, row: dict[str, Any]) -> list[dict[str, str]]:
    annotated = _mappings(_field(row, "pronouns"))
    if annotated:
        return annotated

    extracted = []
    source_words = set(re.findall(r"[a-z']+", source.casefold()))
    for category, source_terms in EN_PRONOUNS.items():
        if not source_words.intersection(source_terms):
            continue
        candidates = [
            term for term in VI_PRONOUNS[category] if _contains(target, term)
        ]
        if len(candidates) == 1:
            extracted.append(
                {"source": category, "target": candidates[0]}
            )
    return extracted


def _chain_id(row: dict[str, Any]) -> str | None:
    sequence = _field(row, "sequence_id") or _field(row, "chapter_id")
    if sequence is not None and str(sequence).strip():
        book = _field(row, "book_id", "")
        return f"{book}:{sequence}"
    book = _field(row, "book_id")
    chapter = _field(row, "chapter_number")
    if book is not None and chapter is not None:
        return f"{book}:{chapter}"
    return None


def _context(glossary: list[dict[str, str]], pronouns: list[dict[str, str]]) -> str:
    rules = []
    if glossary:
        rules.append(
            "Glossary:\n"
            + "\n".join(
                f"{escape(item['source'])} → {escape(item['target'])}"
                for item in glossary
            )
        )
    if pronouns:
        rules.append(
            "Pronouns and forms of address:\n"
            + "\n".join(
                f"{escape(item['source'])} → {escape(item['target'])}"
                for item in pronouns
            )
        )
    book_context = "\n\n".join(rules) or "(none)"
    return (
        "[Book-level context — applies across the book]\n"
        f"{book_context}\n"
        "[Chapter-level context — overrides or specializes book-level context]\n"
        "(none)"
    )


def _user_prompt(
    source: str,
    context: str,
    previous_translation: str,
    row: dict[str, Any],
) -> str:
    book_id = escape(str(row.get("book_id", 0)))
    chapter_number = escape(str(row.get("chapter_number", 0)))
    return (
        f"Book ID: {book_id}\nChapter number: {chapter_number}\n"
        f"<context>\n{context}\n</context>\n"
        f"<previous_translation>\n{escape(previous_translation or NO_PREVIOUS)}\n"
        f"</previous_translation>\n"
        f"<source_text>\n{escape(source)}\n</source_text>\n\n"
        "Chỉ xuất nội dung bản dịch tiếng Việt tương ứng với <source_text>, "
        "không tiêu đề, không lời bình:"
    )


def _record(
    source: str,
    target: str,
    row: dict[str, Any],
    previous_translation: str = "",
    variant: str = "",
) -> dict[str, Any]:
    glossary = _extract_glossary(source, target, row)
    pronouns = _extract_pronouns(source, target, row)
    context = _context(glossary, pronouns)
    user = _user_prompt(source, context, previous_translation, row)
    glossary_required = [
        item["target"] for item in glossary if _contains(target, item["target"])
    ]
    pronouns_required = [
        item["target"] for item in pronouns if _contains(target, item["target"])
    ]
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
            {"role": "assistant", "content": target},
        ],
        "source": source,
        "target": target,
        "context": context,
        "previous_translation": previous_translation,
        "glossary": glossary,
        "pronouns": pronouns,
        "glossary_required": glossary_required,
        "pronouns_required": pronouns_required,
        "variant": variant,
    }


def _read_rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix.casefold() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    else:
        rows = []
        with path.open(encoding="utf-8") as handle:
            for number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"JSONL line {number} must be an object")
                rows.append(row)
    return rows


def _assign_splits(
    rows: list[dict[str, Any]],
    ratios: tuple[float, float, float],
    seed: int,
) -> dict[int, str]:
    names = ("train", "val", "test")
    ordered = list(range(len(rows)))
    random.Random(seed).shuffle(ordered)
    sizes = [0, 0, 0]
    assignments = {}
    for position, index in enumerate(ordered):
        if position < len(names):
            chosen = position
        else:
            chosen = min(
                range(3),
                key=lambda slot: sizes[slot] / ratios[slot],
            )
        assignments[index] = names[chosen]
        sizes[chosen] += 1
    return assignments


def _swap_test_terms(
    test_records: list[dict[str, Any]],
    all_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alternatives = sorted(
        {
            item["target"]
            for record in all_records
            for item in record["glossary"]
            if item["target"]
        }
    )
    variants = []
    for record in test_records:
        for mapping in record["glossary"]:
            source_term, original_term = mapping["source"], mapping["target"]
            if not _contains(record["source"], source_term) or not _contains(
                record["target"], original_term
            ):
                continue
            replacement = next(
                (term for term in alternatives if term.casefold() != original_term.casefold()),
                None,
            )
            if replacement is None:
                break
            changed_target = re.sub(
                re.escape(original_term),
                lambda _: replacement,
                record["target"],
                count=1,
                flags=re.IGNORECASE,
            )
            changed_glossary = [
                dict(item) for item in record["glossary"]
            ]
            changed_glossary = [
                {"source": source_term, "target": replacement}
                if item["source"] == source_term
                else item
                for item in changed_glossary
            ]
            source_row = dict(record["_row"])
            source_row["glossary"] = changed_glossary
            variant = _record(
                record["source"],
                changed_target,
                source_row,
                previous_translation=re.sub(
                    re.escape(original_term),
                    lambda _: replacement,
                    record["previous_translation"],
                    count=1,
                    flags=re.IGNORECASE,
                ),
                variant=f"swapped:{source_term}",
            )
            variants.append(variant)
            break
    return variants


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Raw JSONL or CSV pairs")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "training" / "dynamic_data")
    parser.add_argument("--seed", type=int, default=3407)
    parser.add_argument("--train-ratio", type=float, default=0.9)
    parser.add_argument("--val-ratio", type=float, default=0.05)
    parser.add_argument("--test-ratio", type=float, default=0.05)
    args = parser.parse_args()
    if args.input.suffix.casefold() not in {".jsonl", ".csv"}:
        parser.error("--input must have a .jsonl or .csv extension")
    ratios = (args.train_ratio, args.val_ratio, args.test_ratio)
    if any(ratio <= 0 for ratio in ratios) or abs(sum(ratios) - 1) > 1e-8:
        parser.error("split ratios must be positive and sum to 1")
    raw_rows = _read_rows(args.input)
    pairs = []
    for row in raw_rows:
        pair = _pair(row)
        if pair:
            pairs.append((row, pair[0], pair[1]))
    if len(pairs) < 3:
        raise ValueError("At least three valid source/target pairs are required")

    assignments = _assign_splits([item[0] for item in pairs], ratios, args.seed)
    records: dict[str, list[dict[str, Any]]] = {
        "train": [],
        "val": [],
        "test": [],
    }
    all_records = []
    for index, (row, source, target) in enumerate(pairs):
        split = assignments[index]
        previous = ""
        if index > 0 and assignments[index - 1] == split:
            current_chain = _chain_id(row)
            prior_row = pairs[index - 1][0]
            if current_chain and current_chain == _chain_id(prior_row):
                previous = pairs[index - 1][2]
        explicit_previous = _field(row, "previous_translation")
        if isinstance(explicit_previous, str):
            previous = explicit_previous.strip()
        record = _record(source, target, row, previous_translation=previous)
        record["_row"] = row
        records[split].append(record)
        all_records.append(record)

    variants = _swap_test_terms(records["test"], all_records)
    records["test"].extend(variants)
    for split, split_records in records.items():
        for record in split_records:
            record.pop("_row", None)
        if not split_records:
            raise ValueError(f"The {split} split is empty; provide more input pairs")
        _write_jsonl(args.output_dir / f"{split}.jsonl", split_records)
    print(
        f"Wrote train={len(records['train'])}, val={len(records['val'])}, "
        f"test={len(records['test'])} (including {len(variants)} swapped-term variants) "
        f"to {args.output_dir}"
    )


if __name__ == "__main__":
    main()
