"""Read-only structural validation helpers for baseline input and output records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping


def validate_paragraph_records(records: Iterable[Mapping[str, object]]) -> list[str]:
    """Return structural issues found in paragraph_id/source records."""
    errors: list[str] = []
    seen_ids: set[str] = set()

    for row_number, record in enumerate(records, start=1):
        paragraph_id = record.get("paragraph_id")
        source = record.get("source")

        if not isinstance(paragraph_id, str) or not paragraph_id.strip():
            errors.append(f"row {row_number}: paragraph_id must be a non-empty string")
        elif paragraph_id in seen_ids:
            errors.append(f"row {row_number}: duplicate paragraph_id {paragraph_id!r}")
        else:
            seen_ids.add(paragraph_id)

        if not isinstance(source, str) or not source.strip():
            errors.append(f"row {row_number}: source must be a non-empty string")

    return errors


def validate_translation_records(
    records: Iterable[Mapping[str, object]],
    expected_paragraphs: Iterable[Mapping[str, object]] | None = None,
) -> list[str]:
    """Validate translation rows and, optionally, their one-to-one source mapping."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    expected_by_id: dict[str, str] | None = None

    if expected_paragraphs is not None:
        expected_by_id = {}
        for row_number, paragraph in enumerate(expected_paragraphs, start=1):
            paragraph_id = paragraph.get("paragraph_id")
            source = paragraph.get("source")
            if not isinstance(paragraph_id, str) or not paragraph_id.strip():
                errors.append(
                    f"expected paragraph row {row_number}: "
                    "paragraph_id must be a non-empty string"
                )
                continue
            if paragraph_id in expected_by_id:
                errors.append(
                    f"expected paragraph row {row_number}: "
                    f"duplicate paragraph_id {paragraph_id!r}"
                )
                continue
            if not isinstance(source, str) or not source.strip():
                errors.append(
                    f"expected paragraph row {row_number}: "
                    "source must be a non-empty string"
                )
                continue
            expected_by_id[paragraph_id] = source

    found_ids: set[str] = set()
    for row_number, record in enumerate(records, start=1):
        paragraph_id = record.get("paragraph_id")
        source = record.get("source")
        translation = record.get("translation")

        if not isinstance(paragraph_id, str) or not paragraph_id.strip():
            errors.append(f"row {row_number}: paragraph_id must be a non-empty string")
            continue
        if paragraph_id in seen_ids:
            errors.append(f"row {row_number}: duplicate paragraph_id {paragraph_id!r}")
        seen_ids.add(paragraph_id)

        if not isinstance(source, str) or not source.strip():
            errors.append(f"row {row_number}: source must be a non-empty string")
        if not isinstance(translation, str) or not translation.strip():
            errors.append(f"row {row_number}: translation must be a non-empty string")

        if expected_by_id is not None:
            if paragraph_id not in expected_by_id:
                errors.append(f"row {row_number}: unknown paragraph_id {paragraph_id!r}")
            elif source != expected_by_id[paragraph_id]:
                errors.append(
                    f"row {row_number}: source does not match paragraph "
                    f"{paragraph_id!r}"
                )
        found_ids.add(paragraph_id)

    if expected_by_id is not None:
        for paragraph_id in expected_by_id.keys() - found_ids:
            errors.append(f"missing translation for paragraph_id {paragraph_id!r}")

    return errors
