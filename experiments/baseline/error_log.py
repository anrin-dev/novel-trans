"""Validation helpers for the human-reviewed baseline error log."""

from __future__ import annotations

import csv
from pathlib import Path

ERROR_LOG_HEADER = (
    "run_id",
    "paragraph_id",
    "error_type",
    "severity",
    "note",
    "reviewer_id",
)

ERROR_TYPES = frozenset(
    {
        "wrong_speaker_reference",
        "wrong_relation_term",
        "inconsistent_with_confirmed_kb",
        "temporal_leakage",
        "unjustified_name_or_pronoun",
        "other",
    }
)


def validate_error_log(
    path: Path,
    known_run_ids: set[str] | None = None,
    known_paragraph_ids: set[str] | None = None,
) -> list[str]:
    """Return CSV schema and reference issues; does not score translation quality."""
    errors: list[str] = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                return ["error log is empty and has no header"]
            if tuple(reader.fieldnames) != ERROR_LOG_HEADER:
                return [
                    "header must be exactly: " + ",".join(ERROR_LOG_HEADER)
                ]

            for row_number, row in enumerate(reader, start=2):
                if None in row:
                    errors.append(f"row {row_number}: too many CSV fields")
                    continue
                if any(row.get(field) is None for field in ERROR_LOG_HEADER):
                    errors.append(f"row {row_number}: missing CSV field")
                    continue

                for field in ("run_id", "paragraph_id", "error_type", "severity", "reviewer_id"):
                    if not row[field].strip():
                        errors.append(f"row {row_number}: {field} must not be empty")

                if row["error_type"] not in ERROR_TYPES:
                    errors.append(
                        f"row {row_number}: unsupported error_type {row['error_type']!r}"
                    )

                if known_run_ids is not None and row["run_id"] not in known_run_ids:
                    errors.append(f"row {row_number}: unknown run_id {row['run_id']!r}")
                if (
                    known_paragraph_ids is not None
                    and row["paragraph_id"] not in known_paragraph_ids
                ):
                    errors.append(
                        f"row {row_number}: unknown paragraph_id {row['paragraph_id']!r}"
                    )
    except OSError as error:
        return [f"cannot read error log: {error}"]
    except csv.Error as error:
        return [f"invalid CSV: {error}"]

    return errors
