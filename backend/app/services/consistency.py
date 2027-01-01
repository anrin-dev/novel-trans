from __future__ import annotations

import re
import sqlite3
from typing import Any

from app.services.evaluation import (
    _contains_pronoun,
    _normalized,
    has_cjk_leakage,
    has_untranslated_english,
)

_QUOTE_RE = re.compile(r'["“”]')
_SECTION_HEADER_RE = re.compile(r"^([A-Za-z]+)\s*:\s*(.*)$")
_TERM_CAT_PREFIX_RE = re.compile(r"^\[[a-z0-9_-]+\]\s*", re.IGNORECASE)


def _strip_bullet(text: str) -> str:
    return text.lstrip("-*• ").strip()


def _parse_character_name(entry: str) -> str:
    cleaned = _strip_bullet(entry)
    if not cleaned:
        return ""
    paren = re.match(r"^([^(]+?)\s*\(", cleaned)
    return paren.group(1).strip() if paren else cleaned


def _parse_term_entry(entry: str) -> tuple[str, str] | None:
    cleaned = _TERM_CAT_PREFIX_RE.sub("", _strip_bullet(entry)).strip()
    if "=" not in cleaned:
        return None
    src, tgt = cleaned.split("=", 1)
    src = src.strip()
    tgt = tgt.strip()
    if not src or not tgt:
        return None
    return src, tgt


def _parse_address_entries(entry: str) -> list[tuple[str, str, list[str]]]:
    cleaned = _strip_bullet(entry)
    results: list[tuple[str, str, list[str]]] = []
    for part in cleaned.split(";"):
        part = part.strip()
        if not part:
            continue
        match = re.match(r"^([^>=]+?)>([^=]+?)\s*=\s*(.+)$", part)
        if not match:
            continue
        speaker = match.group(1).strip()
        listener = match.group(2).strip()
        forms = [f.strip() for f in match.group(3).split("/") if f.strip()]
        if speaker and listener and forms:
            results.append((speaker, listener, forms))
    return results


def _parse_character_entry(entry: str) -> tuple[str, str, str] | None:
    cleaned = _strip_bullet(entry)
    if not cleaned:
        return None
    paren = re.match(r"^([^(]+?)\s*\(([^)]+)\)", cleaned)
    if not paren:
        return (cleaned, "", "")
    name = paren.group(1).strip()
    parts = [p.strip().strip('"\'“”') for p in paren.group(2).split(",") if p.strip()]
    gender = parts[0] if parts else ""
    pronoun = parts[1] if len(parts) >= 2 else ""
    return (name, gender, pronoun)


def parse_context(notes: str) -> dict[str, list]:
    """Parse structured book/chapter context notes into terms, address pairs, and characters."""
    terms: list[tuple[str, str]] = []
    address: list[tuple[str, str, list[str]]] = []
    characters: list[str] = []
    character_pronouns: list[tuple[str, str, str]] = []

    if not notes or not notes.strip():
        return {
            "terms": terms,
            "address": address,
            "characters": characters,
            "character_pronouns": character_pronouns,
        }

    section: str | None = None
    for raw_line in notes.splitlines():
        line = raw_line.strip()
        if not line:
            section = None
            continue
        header = _SECTION_HEADER_RE.match(line)
        if header:
            key = header.group(1).lower()
            rest = header.group(2).strip()
            if key in {"terminology", "terms"}:
                section = "terms"
                if rest:
                    for item in rest.split(","):
                        parsed = _parse_term_entry(item)
                        if parsed:
                            terms.append(parsed)
                continue
            if key in {"pronouns", "address"}:
                section = "address"
                if rest:
                    address.extend(_parse_address_entries(rest))
                continue
            if key == "characters":
                section = "characters"
                if rest:
                    for item in rest.split(","):
                        entry = _parse_character_entry(item)
                        if entry and entry[0]:
                            characters.append(entry[0])
                            character_pronouns.append(entry)
                continue
            if key in {"relationships", "gender", "other", "register"}:
                section = None
                continue

        if section == "terms":
            parsed = _parse_term_entry(line)
            if parsed:
                terms.append(parsed)
        elif section == "address":
            address.extend(_parse_address_entries(line))
        elif section == "characters":
            entry = _parse_character_entry(line)
            if entry and entry[0]:
                characters.append(entry[0])
                character_pronouns.append(entry)

    return {
        "terms": terms,
        "address": address,
        "characters": characters,
        "character_pronouns": character_pronouns,
    }


def _contains_source_term(source_text: str, term: str) -> bool:
    norm_term = _normalized(term)
    if not norm_term:
        return False
    return (
        re.search(
            rf"(?<!\w){re.escape(norm_term)}(?!\w)",
            _normalized(source_text),
        )
        is not None
    )


def _merge_contexts(book_notes: str, chapter_notes: str) -> dict[str, list]:
    base = parse_context(book_notes or "")
    override = parse_context(chapter_notes or "")

    term_map: dict[str, tuple[str, str]] = {}
    for src, tgt in base["terms"] + override["terms"]:
        term_map[_normalized(src)] = (src, tgt)

    addr_map: dict[tuple[str, str], tuple[str, str, list[str]]] = {}
    for speaker, listener, forms in base["address"] + override["address"]:
        addr_map[(_normalized(speaker), _normalized(listener))] = (
            speaker,
            listener,
            forms,
        )

    chars_seen: set[str] = set()
    characters: list[str] = []
    for name in base["characters"] + override["characters"]:
        key = _normalized(name)
        if key not in chars_seen:
            chars_seen.add(key)
            characters.append(name)

    char_pronoun_map: dict[str, tuple[str, str, str]] = {}
    for name, gender, pronoun in base["character_pronouns"] + override["character_pronouns"]:
        char_pronoun_map[_normalized(name)] = (name, gender, pronoun)

    return {
        "terms": list(term_map.values()),
        "address": list(addr_map.values()),
        "characters": characters,
        "character_pronouns": list(char_pronoun_map.values()),
    }


def audit_chapter(
    source_text: str,
    translated_text: str | None,
    book_notes: str = "",
    chapter_notes: str = "",
) -> dict[str, Any]:
    """Compute context-consistency score and issues for a single chapter."""
    if not translated_text or not translated_text.strip():
        return {
            "status": "untranslated",
            "checked": 0,
            "passed": 0,
            "score": None,
            "issues": [],
        }

    ctx = _merge_contexts(book_notes, chapter_notes)
    norm_translation = _normalized(translated_text)
    checked = 0
    passed = 0
    issues: list[dict[str, Any]] = []

    for src, tgt in ctx["terms"]:
        if not _contains_source_term(source_text, src):
            continue
        checked += 1
        if _normalized(tgt) in norm_translation:
            passed += 1
        else:
            message = f"“{src}” chưa được dịch thành “{tgt}”"
            if _contains_source_term(translated_text, src):
                message += " (còn giữ nguyên tiếng Anh)"
            issues.append(
                {
                    "type": "term",
                    "source_term": src,
                    "expected": tgt,
                    "message": message,
                }
            )

    has_dialogue = _QUOTE_RE.search(source_text) is not None
    if has_dialogue:
        for speaker, listener, forms in ctx["address"]:
            if not (
                _contains_source_term(source_text, speaker)
                and _contains_source_term(source_text, listener)
            ):
                continue
            checked += 1
            if any(_contains_pronoun(translated_text, form) for form in forms):
                passed += 1
            else:
                expected = "/".join(forms)
                issues.append(
                    {
                        "type": "address",
                        "source_term": f"{speaker}>{listener}",
                        "expected": expected,
                        "message": f"Cặp xưng hô {speaker} → {listener} chưa dùng ({expected})",
                    }
                )

    if has_cjk_leakage(translated_text):
        issues.append(
            {
                "type": "cjk",
                "source_term": None,
                "expected": None,
                "message": "Phát hiện ký tự CJK (Trung/Nhật/Hàn) lẫn trong bản dịch.",
            }
        )
    if has_untranslated_english(source_text, translated_text):
        issues.append(
            {
                "type": "english_leak",
                "source_term": None,
                "expected": None,
                "message": "Phát hiện đoạn văn tiếng Anh chưa được dịch.",
            }
        )

    # Advisory 3rd-person pronoun drift check (does not alter checked/passed/score)
    allowed_pronouns = {
        _normalized(p) for _, _, p in ctx.get("character_pronouns", []) if p
    }
    conflict_pairs = [
        ("anh", "hắn"),
        ("cô", "nàng"),
        ("hắn", "anh"),
    ]
    reported_drifts: set[tuple[str, str]] = set()
    for name, _gender, pronoun in ctx.get("character_pronouns", []):
        if not pronoun or not _contains_source_term(source_text, name):
            continue
        norm_p = _normalized(pronoun)
        for expected_p, conflicting_p in conflict_pairs:
            if norm_p != expected_p or conflicting_p in allowed_pronouns:
                continue
            drift_key = (_normalized(name), conflicting_p)
            if drift_key in reported_drifts:
                continue
            if _contains_pronoun(translated_text, conflicting_p):
                reported_drifts.add(drift_key)
                issues.append(
                    {
                        "type": "pronoun_drift",
                        "source_term": name,
                        "expected": pronoun,
                        "message": (
                            f"Nhân vật {name} dùng ngôi 3 “{pronoun}” "
                            f"nhưng bản dịch có lẫn “{conflicting_p}”"
                        ),
                    }
                )

    score = round((passed / checked) * 100.0, 1) if checked > 0 else None
    return {
        "status": "audited",
        "checked": checked,
        "passed": passed,
        "score": score,
        "issues": issues,
    }


def audit_book(db: sqlite3.Connection, book_id: int) -> dict[str, Any] | None:
    book = db.execute(
        "SELECT id, title, context_notes FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if book is None:
        return None

    chapters = db.execute(
        """
        SELECT id, chapter_number, title, source_text, context_notes, translated_text
        FROM book_chapters
        WHERE book_id = ?
        ORDER BY chapter_number
        """,
        (book_id,),
    ).fetchall()

    total_checked = 0
    total_passed = 0
    translated_chapters = 0
    chapter_reports: list[dict[str, Any]] = []

    for ch in chapters:
        result = audit_chapter(
            ch["source_text"],
            ch["translated_text"],
            book["context_notes"] or "",
            ch["context_notes"] or "",
        )
        if result["status"] == "audited":
            translated_chapters += 1
        total_checked += result["checked"]
        total_passed += result["passed"]
        chapter_reports.append(
            {
                "chapter_id": ch["id"],
                "chapter_number": ch["chapter_number"],
                "title": ch["title"],
                **result,
            }
        )

    book_score = (
        round((total_passed / total_checked) * 100.0, 1) if total_checked > 0 else None
    )
    return {
        "book_id": book["id"],
        "title": book["title"],
        "score": book_score,
        "checked": total_checked,
        "passed": total_passed,
        "translated_chapters": translated_chapters,
        "chapters": chapter_reports,
    }


def audit_library(db: sqlite3.Connection) -> dict[str, Any]:
    books = db.execute("SELECT id FROM books ORDER BY id DESC").fetchall()
    total_checked = 0
    total_passed = 0
    summaries: list[dict[str, Any]] = []

    for row in books:
        report = audit_book(db, row["id"])
        if report is None:
            continue
        total_checked += report["checked"]
        total_passed += report["passed"]
        summaries.append(
            {
                "book_id": report["book_id"],
                "title": report["title"],
                "score": report["score"],
                "checked": report["checked"],
                "passed": report["passed"],
                "translated_chapters": report["translated_chapters"],
            }
        )

    lib_score = (
        round((total_passed / total_checked) * 100.0, 1) if total_checked > 0 else None
    )
    return {
        "score": lib_score,
        "checked": total_checked,
        "passed": total_passed,
        "books": summaries,
    }
