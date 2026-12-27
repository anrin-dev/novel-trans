import json
import re
from pathlib import Path
from typing import Any, Protocol


BOOK_CONTEXT_LIMIT = 20_000
CHAPTER_CONTEXT_LIMIT = 20_000
COMPOSED_CONTEXT_LIMIT = BOOK_CONTEXT_LIMIT + CHAPTER_CONTEXT_LIMIT

SHARED_TRANSLATION_SYSTEM_PROMPT = (
    "Translate <source> from English into Vietnamese, follow <context>, "
    "output only the translation, no speaker tags."
)


class ContextLimitExceeded(ValueError):
    def __init__(self, scope: str, size: int, limit: int) -> None:
        self.scope = scope
        self.size = size
        self.limit = limit
        super().__init__(
            f"{scope} context exceeds the {limit:,}-character limit "
            f"(received {size:,}). Shorten it and retry."
        )


class ComposedContext:
    def __init__(self, book_notes: str = "", chapter_notes: str = "") -> None:
        self.book_notes = book_notes.strip()
        self.chapter_notes = chapter_notes.strip()

        if len(self.book_notes) > BOOK_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Book",
                len(self.book_notes),
                BOOK_CONTEXT_LIMIT,
            )
        if len(self.chapter_notes) > CHAPTER_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Chapter",
                len(self.chapter_notes),
                CHAPTER_CONTEXT_LIMIT,
            )
        composed_size = len(self.book_notes) + len(self.chapter_notes)
        if composed_size > COMPOSED_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Combined",
                composed_size,
                COMPOSED_CONTEXT_LIMIT,
            )


class ContextProvider(Protocol):
    def get_context(
        self,
        book_id: int,
        chapter_number: int,
        book_notes: str,
        chapter_notes: str,
    ) -> ComposedContext:
        """Return translation context for a chapter without mutating its source."""


class ManualNotesContextProvider:
    """Provide user-authored notes now; a confirmed-KB adapter can replace this later."""

    def get_context(
        self,
        book_id: int,
        chapter_number: int,
        book_notes: str,
        chapter_notes: str,
    ) -> ComposedContext:
        return ComposedContext(book_notes=book_notes, chapter_notes=chapter_notes)


def build_context_prompt(
    source: str,
    *,
    register: str,
    characters: list[str] | None = None,
    address: str | None = None,
    terms: list[str] | None = None,
    previous: list[str] | str | None = None,
    context_text: str | None = None,
) -> str:
    """Render the canonical context/source envelope used by train, eval and runtime."""
    if register not in {"classic_fantasy", "modern_scifi"}:
        raise ValueError("register must be classic_fantasy or modern_scifi")
    if not source.strip():
        raise ValueError("source must not be empty")
    previous_sentences = [previous] if isinstance(previous, str) else previous
    if previous_sentences and not 1 <= len(previous_sentences) <= 3:
        raise ValueError("previous must contain 1–3 approved sentences")
    if context_text is None:
        lines = [f"register: {register}"]
        if characters:
            lines.append("characters: " + ", ".join(characters))
        if address:
            lines.append(f"address: {address}")
        if terms:
            lines.append("terms: " + ", ".join(terms))
        context_text = "\n".join(lines)
    context_text = context_text.strip() or "(none)"
    context_text += "\nprevious: " + (" ".join(previous_sentences) if previous_sentences else "...")
    return "<context>\n" + context_text + "\n</context>\n<source>\n" + source + "\n</source>"


JSONL_FIELDS = {"id", "type", "register", "pair_id", "tagged", "book", "split", "context", "source", "target", "must", "must_not"}
SPEAKER_TAG_RE = re.compile(r"\[[^\]\r\n]*>[^\]\r\n]*\]")


def validate_jsonl(
    path: str | Path,
    *,
    expected_counts: dict[str, int] | None = None,
    expected_type_counts: dict[str, int] | None = None,
    expected_register_counts: dict[str, int] | None = None,
    train_names: set[str] | None = None,
    train_books: set[str] | None = None,
) -> list[str]:
    """Validate dataset schema, split totals, contrast pairs and held-out leakage."""
    errors: list[str] = []
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_no}: invalid JSON ({exc.msg})")
            continue
        if not isinstance(row, dict):
            errors.append(f"line {line_no}: row must be an object")
            continue
        missing = JSONL_FIELDS - row.keys()
        extra = row.keys() - JSONL_FIELDS
        if missing or extra:
            errors.append(f"line {line_no}: missing {sorted(missing)}, unexpected {sorted(extra)}")
        if row.get("register") not in {"classic_fantasy", "modern_scifi"}:
            errors.append(f"line {line_no}: invalid register")
        if row.get("split") not in {"train", "val", "test"}:
            errors.append(f"line {line_no}: invalid split")
        target = row.get("target")
        if isinstance(target, str) and SPEAKER_TAG_RE.search(target):
            errors.append(f"line {line_no}: target must not contain a speaker tag")
        for field in ("must", "must_not"):
            if field in row and (not isinstance(row[field], list) or not all(isinstance(x, str) for x in row[field])):
                errors.append(f"line {line_no}: {field} must be a string list")
        rows.append(row)
    train_rows = [row for row in rows if row.get("split") == "train"]
    development_rows = [row for row in rows if row.get("split") in {"train", "val"}]
    if expected_counts is not None:
        for split, expected in expected_counts.items():
            actual = sum(row.get("split") == split for row in rows)
            if actual != expected:
                errors.append(f"{split}: expected {expected} rows, got {actual}")
    for label, field, expected_counts_by_value in (
        ("type", "type", expected_type_counts),
        ("register", "register", expected_register_counts),
    ):
        if expected_counts_by_value is None:
            continue
        actual_counts: dict[str, int] = {}
        for row in train_rows:
            value = row.get(field)
            actual_counts[value] = actual_counts.get(value, 0) + 1
        for value in set(expected_counts_by_value) | set(actual_counts):
            expected = expected_counts_by_value.get(value, 0)
            actual = actual_counts.get(value, 0)
            if actual != expected:
                errors.append(
                    f"train {label} {value!r}: expected {expected} rows, got {actual}"
                )
    pairs: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row.get("pair_id"):
            pairs.setdefault(row["pair_id"], []).append(row)
    for pair_id, pair in pairs.items():
        if len(pair) != 2:
            errors.append(f"pair {pair_id}: expected exactly 2 rows, got {len(pair)}")
            continue
        left, right = pair
        if left.get("source") != right.get("source") or left.get("register") != right.get("register") or left.get("tagged") != right.get("tagged"):
            errors.append(f"pair {pair_id}: source, register and tagged must be identical")
        left_context = left.get("context", {})
        right_context = right.get("context", {})
        if not isinstance(left_context, dict) or not isinstance(right_context, dict):
            errors.append(f"pair {pair_id}: context must be an object")
            continue
        keys = set(left_context) | set(right_context)
        changed = [key for key in keys if left_context.get(key) != right_context.get(key)]
        if len(changed) != 1:
            errors.append(f"pair {pair_id}: expected exactly one context factor, got {sorted(changed)}")
    if rows:
        names = {
            name
            for row in development_rows
            for name in (
                row.get("context", {}).get("characters", [])
                if isinstance(row.get("context"), dict)
                else []
            )
        } | (train_names or set())
        books = {row.get("book") for row in development_rows} | (train_books or set())
        for row in rows:
            if row.get("split") not in {"test", "smoke"}:
                continue
            context = row.get("context", {})
            leaked_names = names.intersection(context.get("characters", []) if isinstance(context, dict) else [])
            if leaked_names:
                errors.append(f"test row {row.get('id')}: training character leakage {sorted(leaked_names)}")
            if row.get("book") in books:
                errors.append(f"test row {row.get('id')}: training book leakage {row.get('book')}")
    return errors
