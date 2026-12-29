"""Phase 3 drafting, review, merge, and validation tooling.

The model is deliberately constrained to return only ``source`` and ``target``.
All context, contrast metadata, and review decisions stay in local files.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE30 = ROOT / "experiments" / "runs" / "baseline30.jsonl"
REVIEW_FIELDS = ["id", "status", "edited_source", "edited_target", "notes"]
ALLOWED_REVIEW_STATUSES = {"approve", "edit", "reject"}
SPEAKER_TAG_RE = re.compile(r"\[[^\]\r\n]*>[^\]\r\n]*\]")
SPEAKER_NAME_RE = re.compile(r"\[([^>\]\r\n]+)>([^\]\r\n]+)\]")
ATTRIBUTED_NAME_RE = re.compile(
    r"\b([A-Z][a-z]+)\s+(?:said|asked|replied|answered|whispered|called)\b"
)
PILOT_TYPE_QUOTAS = {
    "address-contrast": 10,
    "term-contrast": 8,
    "mid-chunk address switch": 2,
    "noise or conflicting previous": 3,
    "unknown info → neutral": 2,
    "hand-edited style": 5,
}
PILOT_NAME_BANK = [
    "Caelen", "Veyra", "Mireth", "Orwyn", "Selka", "Tavian", "Neris", "Quorin",
    "Avel", "Briska", "Damar", "Elira", "Fenn", "Gavren", "Hessa", "Ilyan",
    "Jorek", "Kessa", "Lorin", "Maelis", "Navor", "Olyra", "Perrin", "Raska",
    "Soren", "Teyla", "Uldren", "Vaska", "Weylin", "Xara", "Yorin", "Zevra",
    "Aeron", "Bren", "Cira", "Dalen", "Eryn", "Fara", "Galen", "Harin",
    "Iria", "Jalen", "Korin", "Lysa", "Marek", "Nira", "Oren", "Pella",
    "Qira", "Rian", "Sela", "Toren", "Una", "Varen", "Wera", "Xerin",
    "Yara", "Zorin", "Alen", "Bera", "Calen", "Dira", "Evan", "Felin",
]
PILOT_TERM_PAIRS = {
    "watchtower": "tháp canh",
    "starship": "tàu vũ trụ",
    "sigil": "ấn ký",
    "airlock": "khoang khóa khí",
    "wardstone": "đá hộ mệnh",
    "reactor": "lò phản ứng",
    "horizon": "chân trời",
    "navigation": "điều hướng",
    "rune": "chữ rune",
    "beacon": "đèn hiệu",
    "archive": "kho lưu trữ",
    "shield": "lá chắn",
}
PILOT_GLOSSARY = list(PILOT_TERM_PAIRS)


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _name_before_parenthesis(value: Any) -> str:
    return _text(value).split("(", 1)[0].strip()


def _names_from_row(row: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    context = row.get("context", {})
    characters = context.get("characters", []) if isinstance(context, dict) else []
    if isinstance(characters, str):
        characters = [characters]
    for character in characters:
        name = _name_before_parenthesis(character)
        if name:
            names.add(name.casefold())
    source = _text(row.get("source"))
    for match in SPEAKER_NAME_RE.finditer(source):
        names.add(match.group(1).strip().casefold())
        names.add(match.group(2).strip().casefold())
    for match in ATTRIBUTED_NAME_RE.finditer(source):
        names.add(match.group(1).casefold())
    return names


def baseline30_names(path: str | Path = DEFAULT_BASELINE30) -> set[str]:
    """Return names from baseline30, comparing only text before ``(``."""
    candidate = Path(path)
    if not candidate.exists():
        return set()
    names: set[str] = set()
    for line in candidate.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if isinstance(row, dict):
            names.update(_names_from_row(row))
    return names


def _contains_form(text: str, form: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(form.casefold())}(?!\w)", text.casefold()) is not None


def _has_only_latin_letters(text: str) -> bool:
    for character in text:
        if not character.isalpha():
            continue
        if "LATIN" not in unicodedata.name(character, ""):
            return False
    return True


def target_issues(
    target: Any,
    *,
    must: Iterable[str] = (),
    blocked_names: Iterable[str] = (),
) -> list[str]:
    """Return hard failures for a generated or reviewed target."""
    issues: list[str] = []
    if not isinstance(target, str) or not target.strip():
        return ["target must be a non-empty string"]
    if SPEAKER_TAG_RE.search(target):
        issues.append("target must not contain a speaker tag")
    if not _has_only_latin_letters(target):
        issues.append("target contains non-Latin text")
    missing = [form for form in must if form and not _contains_form(target, form)]
    if missing:
        issues.append(f"missing required forms: {missing}")
    leaked = [
        name
        for name in blocked_names
        if name and _contains_form(target, _name_before_parenthesis(name))
    ]
    if leaked:
        issues.append(f"blocked baseline30 name leakage: {leaked}")
    return issues


def _sentence_count(text: str) -> int:
    return len(re.findall(r"[.!?]+(?=\s|$)", text.strip()))


def _model_output_issues(source: Any, target: Any, row: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    if not isinstance(source, str) or not source.strip() or not isinstance(target, str) or not target.strip():
        return issues
    combined = f"{source}\n{target}"
    if re.search(r"\[[^\]\r\n]*>[^\]\r\n]*\]|\b[^\s:>]+\s*>\s*[^\s:>]+\s*:", combined):
        issues.append("model output must not contain a speaker prefix")
    context = row.get("context", {})
    characters = context.get("characters", []) if isinstance(context, dict) else []
    if isinstance(characters, str):
        characters = [characters]
    for character in characters:
        name = _name_before_parenthesis(character).casefold()
        if name and _contains_form(combined, name):
            issues.append(f"model output must not contain speaker name: {name}")
    if _sentence_count(source) not in {2, 3, 4}:
        issues.append("source must contain 2-4 sentences")
    return issues


def _source_requirements(row: dict[str, Any]) -> tuple[list[str], str]:
    glossary = row.get("source_must", row.get("glossary_terms", row.get("glossary", [])))
    if isinstance(glossary, str):
        glossary = [glossary]
    if not isinstance(glossary, (list, tuple, set)):
        glossary = []
    required_tag = _text(row.get("required_speaker_tag"))
    return [item for item in glossary if isinstance(item, str) and item.strip()], required_tag


def _constraint_forms(address: str, terms: list[str]) -> tuple[list[str], list[str]]:
    must: list[str] = []
    must_not: list[str] = []
    if "=" in address:
        address_forms = [form.strip() for form in address.split("=", 1)[1].split("/") if form.strip()]
        must.extend(address_forms)
        if address_forms == ["ta", "ngươi"]:
            must_not.extend(["tôi", "bạn"])
        elif address_forms == ["tôi", "bạn"]:
            must_not.extend(["ta", "ngươi"])
    for term in terms:
        if "=" in term:
            _, value = term.split("=", 1)
            value = value.strip()
            if value:
                must.append(value)
                canonical = PILOT_TERM_PAIRS.get(term.split("=", 1)[0].strip().casefold())
                if canonical and canonical != value:
                    must_not.append(canonical)
    return list(dict.fromkeys(must)), list(dict.fromkeys(must_not))


def source_issues(
    source: Any,
    row: dict[str, Any],
    *,
    expected_source: str | None = None,
    seen_sources: Iterable[str] = (),
) -> list[str]:
    """Return hard failures for a model-written English source."""
    if not isinstance(source, str) or not source.strip():
        return ["source must be a non-empty string"]
    issues: list[str] = []
    if expected_source is not None and source != expected_source:
        issues.append("contrast side B source must match side A exactly")
    glossary, _required_tag = _source_requirements(row)
    missing_terms = [term for term in glossary if not _contains_form(source, term)]
    if missing_terms:
        issues.append(f"source missing English glossary terms: {missing_terms}")
    normalized = _normalized_source(source)
    expected_normalized = _normalized_source(expected_source) if expected_source is not None else ""
    if normalized in {_normalized_source(item) for item in seen_sources} and normalized != expected_normalized:
        issues.append("source duplicates another row")
    return issues


def build_model_prompt(row: dict[str, Any]) -> str:
    """Build the model prompt while keeping output contract explicit."""
    context = row.get("context", {})
    if not isinstance(context, dict):
        context = {}
    source_must, _required_tag = _source_requirements(row)
    expected_source = _text(row.get("expected_source"))
    source = expected_source or _text(row.get("source"))
    if source:
        opening = "Translate the source into Vietnamese."
    else:
        opening = "Write a new English source (2-4 sentences, one speaker) and translate it into Vietnamese."
    address = _text(context.get("address"))
    if address and ">" not in address and "=" not in address:
        speaker_match = SPEAKER_TAG_RE.search(source)
        if speaker_match:
            speakers = speaker_match.group(0)[1:-1]
            address = f"{speakers} = {address}"
    lines: list[str] = []
    values = [
        ("register", context.get("register", row.get("register"))),
        ("characters", ", ".join(map(str, context.get("characters", [])))),
        ("address", address),
        ("terms", ", ".join(map(str, context.get("terms", [])))),
        ("scene_hint", row.get("scene_hint")),
    ]
    for label, value in values:
        if value is not None and _text(value).strip():
            lines.append(f"{label}: {_text(value)}")
    if source_must:
        lines.append(f"source_must: required English words: {', '.join(source_must)}")
    must = row.get("must", [])
    if must:
        lines.append(f"must: required Vietnamese words: {', '.join(map(str, must))}")
    if source:
        lines.append(f"source: {source}")
        if row.get("contrast_side") == "B":
            source_rule = f"Copy side A source exactly: {source}"
        else:
            source_rule = "Use the source exactly as given and do not write a new source."
    else:
        source_rule = "Do not write names or an A>B: prefix in either source or target; the code adds the tag for tagged rows."
    return (
        opening + "\n"
        + "\n".join(lines)
        + f"\n{source_rule}\n"
        + "Output JSON only with exactly two string keys: source and target. "
        "Write no explanation, tags, names, speaker prefixes, or extra keys.\n"
    )


def _first_json_object(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL | re.IGNORECASE).strip()
    cleaned = re.sub(r"```(?:json)?", "", cleaned, flags=re.IGNORECASE).replace("```", "").strip()
    decoder = json.JSONDecoder()
    for start, character in enumerate(cleaned):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(cleaned[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("model output must be JSON")


def _prefix_required_speaker_tag(source: str, row: dict[str, Any]) -> str:
    required_tag = _text(row.get("required_speaker_tag"))
    if row.get("tagged") and required_tag and not source.lstrip().startswith(required_tag):
        return f"{required_tag} {source.lstrip()}"
    return source


def parse_model_output(
    raw: str,
    row: dict[str, Any],
    blocked_names: Iterable[str] = (),
    *,
    expected_source: str | None = None,
    seen_sources: Iterable[str] = (),
) -> dict[str, str]:
    """Parse strict output; only contrast side B has an exact source constraint."""
    value = _first_json_object(raw)
    if not isinstance(value, dict) or set(value) != {"source", "target"}:
        raise ValueError("model output must contain only source and target")
    source = value.get("source")
    target = value.get("target")
    if expected_source is None and row.get("contrast_side") == "B":
        expected_source = row.get("expected_source")
        if not isinstance(expected_source, str) or not expected_source:
            raise ValueError("contrast side B requires side A source")
    model_source = source
    if row.get("contrast_side") == "B" and source == expected_source:
        model_source = re.sub(r"^\[[^\]]+\]\s*", "", source)
    output_issues = _model_output_issues(model_source, target, row)
    if output_issues:
        raise ValueError("; ".join(output_issues))
    if isinstance(source, str):
        source = _prefix_required_speaker_tag(source, row)
    source_failures = source_issues(
        source,
        row,
        expected_source=expected_source,
        seen_sources=seen_sources,
    )
    if source_failures:
        raise ValueError("; ".join(source_failures))
    issues = target_issues(target, must=row.get("must", []), blocked_names=blocked_names)
    if issues:
        raise ValueError("; ".join(issues))
    return {"source": source, "target": target}


def write_review_csv(rows: Iterable[dict[str, Any]], path: str | Path) -> Path:
    """Write one BOM-marked UTF-8 review file."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "id": row["id"],
                "status": row.get("_review_status", "approve"),
                "edited_source": row["source"],
                "edited_target": row["target"],
                "notes": row.get("_review_notes", ""),
            })
    return output


def read_review_csv(path: str | Path) -> dict[str, dict[str, str]]:
    """Read and validate approve/edit/reject decisions from the BOM CSV."""
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != REVIEW_FIELDS:
            raise ValueError(f"review CSV columns must be {REVIEW_FIELDS}")
        decisions: dict[str, dict[str, str]] = {}
        for number, row in enumerate(reader, start=2):
            item_id = _text(row.get("id"))
            status = _text(row.get("status")).casefold()
            if not item_id or status not in ALLOWED_REVIEW_STATUSES:
                raise ValueError(f"review CSV row {number}: invalid id or status")
            if item_id in decisions:
                raise ValueError(f"review CSV row {number}: duplicate id {item_id}")
            decisions[item_id] = {
                "status": status,
                "edited_source": _text(row.get("edited_source")),
                "edited_target": _text(row.get("edited_target")),
                "notes": _text(row.get("notes")),
            }
    return decisions


def merge_approved_rows(
    drafts: Iterable[dict[str, Any]],
    decisions: dict[str, dict[str, str]],
    *,
    blocked_names: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Apply review decisions, drop rejects, and reject invalid edits."""
    merged: list[dict[str, Any]] = []
    for draft in drafts:
        item_id = _text(draft.get("id"))
        decision = decisions.get(item_id)
        if decision is None:
            raise ValueError(f"missing review decision for {item_id}")
        if decision["status"] == "reject":
            continue
        source = decision["edited_source"] or draft.get("source", "")
        target = decision["edited_target"] or draft.get("target", "")
        if source != draft.get("source") and decision["status"] == "approve":
            raise ValueError(f"approve decision changed source for {item_id}")
        issues = target_issues(target, must=draft.get("must", []), blocked_names=blocked_names)
        if issues:
            raise ValueError(f"reviewed row {item_id}: {'; '.join(issues)}")
        row = dict(draft)
        row["source"] = source
        row["target"] = target
        merged.append(row)
    return merged


def validate_merged_rows(
    rows: Iterable[dict[str, Any]], *, blocked_names: Iterable[str] = ()
) -> list[str]:
    """Validate final rows without invoking a model."""
    errors: list[str] = []
    seen: set[str] = set()
    for number, row in enumerate(rows, start=1):
        item_id = _text(row.get("id"))
        if not item_id or item_id in seen:
            errors.append(f"row {number}: invalid or duplicate id")
        seen.add(item_id)
        errors.extend(f"row {number}: {issue}" for issue in target_issues(
            row.get("target"), must=row.get("must", []), blocked_names=blocked_names
        ))
        if not isinstance(row.get("context"), dict):
            errors.append(f"row {number}: context must be an object")
        if "pair_id" not in row:
            errors.append(f"row {number}: pair_id is required")
    return errors


def _normalized_source(value: Any) -> str:
    return " ".join(_text(value).casefold().split())


def validate_pilot_rows(
    rows: Iterable[dict[str, Any]],
    baseline_rows: Iterable[dict[str, Any]],
    *,
    expected_size: int = 30,
) -> list[str]:
    """Check pilot size, quotas, directed addresses, contrast pairs, and leakage."""
    pilot = list(rows)
    baseline = list(baseline_rows)
    errors: list[str] = []
    if len(pilot) != expected_size:
        errors.append(f"pilot must contain {expected_size} rows")
    type_counts: dict[str, int] = {}
    register_counts: dict[str, int] = {}
    baseline_sources = {_normalized_source(row.get("source")) for row in baseline}
    baseline_names: set[str] = set()
    for row in baseline:
        baseline_names.update(_names_from_row(row))
    pilot_names: set[str] = set()
    pairs: dict[str, list[dict[str, Any]]] = {}
    source_rows: dict[str, list[dict[str, Any]]] = {}
    for number, row in enumerate(pilot, start=1):
        row_type = _text(row.get("type"))
        register = _text(row.get("register"))
        type_counts[row_type] = type_counts.get(row_type, 0) + 1
        register_counts[register] = register_counts.get(register, 0) + 1
        source = _normalized_source(row.get("source"))
        if source in baseline_sources:
            errors.append(f"row {number}: source overlaps baseline30")
        errors.extend(
            f"row {number}: {issue}"
            for issue in source_issues(
                row.get("source"),
                row,
                expected_source=(
                    row.get("expected_source")
                    if row.get("contrast_side") == "B" else None
                ),
            )
        )
        if source:
            source_rows.setdefault(source, []).append(row)
        pilot_names.update(_names_from_row(row))
        pair_id = _text(row.get("pair_id"))
        if pair_id:
            pairs.setdefault(pair_id, []).append(row)
        address = row.get("context", {}).get("address") if isinstance(row.get("context"), dict) else None
        if address and (">" not in str(address) or "=" not in str(address)):
            errors.append(f"row {number}: address must be directed as A>B = form/form")
        characters = row.get("context", {}).get("characters", []) if isinstance(row.get("context"), dict) else []
        for character in characters if isinstance(characters, list) else [characters]:
            if re.search(r"\d", _name_before_parenthesis(character)):
                errors.append(f"row {number}: speaker names must not contain digits")
        terms = row.get("context", {}).get("terms", []) if isinstance(row.get("context"), dict) else []
        for term in terms if isinstance(terms, list) else [terms]:
            key, separator, value = _text(term).partition("=")
            canonical = PILOT_TERM_PAIRS.get(key.strip().casefold())
            if not separator or canonical is None or value.strip() != canonical:
                errors.append(f"row {number}: invalid Vietnamese term pair")
        expected_must, expected_must_not = _constraint_forms(_text(address), terms if isinstance(terms, list) else [])
        if row.get("must", []) != expected_must or row.get("must_not", []) != expected_must_not:
            errors.append(f"row {number}: must/must_not do not match address and terms")
    for row_type, expected in PILOT_TYPE_QUOTAS.items():
        if type_counts.get(row_type, 0) != expected:
            errors.append(f"type {row_type}: expected {expected}, found {type_counts.get(row_type, 0)}")
    if register_counts.get("classic_fantasy", 0) != expected_size // 2:
        errors.append("pilot must contain 15 classic_fantasy rows")
    if register_counts.get("modern_scifi", 0) != expected_size // 2:
        errors.append("pilot must contain 15 modern_scifi rows")
    for pair_id, pair_rows in pairs.items():
        sources = {_normalized_source(row.get("source")) for row in pair_rows}
        if len(pair_rows) > 1 and len(sources) != 1:
            errors.append(f"pair {pair_id}: contrast rows must reuse the same source")
    for source, source_group in source_rows.items():
        pair_ids = {_text(row.get("pair_id")) for row in source_group}
        if len(source_group) > 1 and len(pair_ids) != 1:
            errors.append(f"source duplicates another row: {source}")
    overlap = sorted(pilot_names & baseline_names)
    if overlap:
        errors.append(f"pilot names overlap baseline30: {overlap}")
    return errors


def build_pilot_specs(
    baseline_rows: Iterable[dict[str, Any]],
    *,
    expected_size: int = 30,
) -> list[dict[str, Any]]:
    """Build row specs; the model supplies all English source text."""
    baseline = list(baseline_rows)
    baseline_names: set[str] = set()
    for row in baseline:
        baseline_names.update(_names_from_row(row))
    names = [
        name for name in PILOT_NAME_BANK
        if name.casefold() not in baseline_names
    ]
    if len(names) < 2:
        raise ValueError("baseline30 blocks the pilot name bank")
    if sum(PILOT_TYPE_QUOTAS.values()) != expected_size:
        raise ValueError("pilot quotas do not add up to expected size")

    specs: list[dict[str, Any]] = []
    pair_number = 1
    name_number = 0
    pair_registers = ["classic_fantasy"] * 5 + ["modern_scifi"] * 4
    single_registers = ["classic_fantasy"] * 5 + ["modern_scifi"] * 7
    pair_index = 0
    single_index = 0

    def make_spec(
        row_type: str,
        register: str,
        *,
        pair_id: str | None,
        side: str | None,
        name_a: str,
        name_b: str,
        address: str,
        terms: list[str],
        scene_hint: str,
        glossary: str,
    ) -> dict[str, Any]:
        must, must_not = _constraint_forms(f"{name_a}>{name_b} = {address}", terms)
        return {
            "id": f"pilot-{len(specs) + 1:02d}",
            "type": row_type,
            "register": register,
            "pair_id": pair_id,
            "contrast_side": side,
            "tagged": True,
            "book": "pilot",
            "split": "phase3_pilot",
            "context": {
                "register": register,
                "characters": [f"{name_a} (nam)", f"{name_b} (nữ)"],
                "address": f"{name_a}>{name_b} = {address}",
                "terms": terms,
            },
            "scene_hint": scene_hint,
            "source_must": [glossary],
            "required_speaker_tag": f"[{name_a}>{name_b}]",
            "must": must,
            "must_not": must_not,
        }

    for row_type, quota in PILOT_TYPE_QUOTAS.items():
        if row_type in {"address-contrast", "term-contrast"}:
            for _ in range(quota // 2):
                register = pair_registers[pair_index]
                pair_index += 1
                name_a = names[name_number]
                name_b = names[name_number + 1]
                name_number += 2
                pair_label = f"pilot-{pair_number:02d}"
                pair_id = f"pilot-pair-{pair_number:02d}"
                pair_number += 1
                glossary = PILOT_GLOSSARY[len(specs) % len(PILOT_GLOSSARY)]
                scene = f"A tense {register.replace('_', ' ')} exchange near a damaged beacon."
                side_a = make_spec(
                    row_type, register, pair_id=pair_id, side="A", name_a=name_a,
                    name_b=name_b, address="ta/ngươi", terms=[f"{glossary} = {PILOT_TERM_PAIRS[glossary]}"],
                    scene_hint=scene, glossary=glossary,
                )
                side_b_address = "tôi/bạn" if row_type == "address-contrast" else "ta/ngươi"
                side_b_terms = side_a["context"]["terms"]
                side_b = make_spec(
                    row_type, register, pair_id=pair_id, side="B", name_a=name_a,
                    name_b=name_b, address=side_b_address, terms=side_b_terms,
                    scene_hint=scene, glossary=glossary,
                )
                side_a["id"] = f"{pair_label}a"
                side_b["id"] = f"{pair_label}b"
                specs.extend([side_a, side_b])
        else:
            for _ in range(quota):
                register = single_registers[single_index]
                single_index += 1
                name_a = names[name_number]
                name_b = names[name_number + 1]
                name_number += 2
                glossary = PILOT_GLOSSARY[len(specs) % len(PILOT_GLOSSARY)]
                specs.append(make_spec(
                    row_type, register, pair_id=None, side=None, name_a=name_a,
                    name_b=name_b, address="ta/ngươi", terms=[f"{glossary} = {PILOT_TERM_PAIRS[glossary]}"],
                    scene_hint=f"A short {register.replace('_', ' ')} scene involving {glossary}.",
                    glossary=glossary,
                ))
    return specs


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    draft = sub.add_parser("draft", help="create strict draft rows and review CSV")
    draft.add_argument("--input", type=Path, required=True)
    draft.add_argument("--output", type=Path, required=True)
    draft.add_argument("--review-csv", type=Path, required=True)
    merge = sub.add_parser("merge", help="merge reviewed rows and validate")
    merge.add_argument("--drafts", type=Path, required=True)
    merge.add_argument("--review-csv", type=Path, required=True)
    merge.add_argument("--output", type=Path, required=True)
    merge.add_argument("--baseline30", type=Path, default=DEFAULT_BASELINE30)
    args = parser.parse_args()
    if args.command == "draft":
        rows = _load_jsonl(args.input)
        _write_jsonl(args.output, rows)
        write_review_csv(rows, args.review_csv)
        print(f"Wrote {len(rows)} draft rows and one UTF-8 BOM review CSV")
        return
    drafts = _load_jsonl(args.drafts)
    merged = merge_approved_rows(drafts, read_review_csv(args.review_csv), blocked_names=baseline30_names(args.baseline30))
    errors = validate_merged_rows(merged, blocked_names=baseline30_names(args.baseline30))
    if errors:
        raise SystemExit("\n".join(errors))
    _write_jsonl(args.output, merged)
    print(f"Wrote {len(merged)} approved rows to {args.output}")


if __name__ == "__main__":
    main()
