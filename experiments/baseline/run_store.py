"""Persistence helpers for baseline result and run metadata files."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path

from .dataset_validation import validate_translation_records

_RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_SHA256_PATTERN = re.compile(r"[0-9a-fA-F]{64}\Z")
_REQUIRED_METADATA_FIELDS = {
    "run_id",
    "model",
    "prompt_version",
    "prompt_hash",
    "parameters",
    "run_date",
    "condition",
}
_OPTIONAL_METADATA_FIELDS = {"kb_hash"}
_SENSITIVE_KEY_PARTS = (
    "apikey",
    "accesstoken",
    "authorization",
    "credential",
    "password",
    "secret",
)


def sha256_text(text: str) -> str:
    """Return the SHA-256 hex digest of the exact UTF-8 encoded text."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def default_output_dir() -> Path:
    """Return the project-level data/outputs/baseline path without creating it."""
    project_root = Path(__file__).resolve().parents[2]
    return project_root / "data" / "outputs" / "baseline"


def _contains_sensitive_parameter_key(value: object, path: str = "parameters") -> str | None:
    if isinstance(value, Mapping):
        for key, nested_value in value.items():
            normalized_key = re.sub(r"[^a-z0-9]", "", str(key).lower())
            contains_sensitive_name = any(
                part in normalized_key for part in _SENSITIVE_KEY_PARTS
            )
            is_token_credential = (
                normalized_key == "token" or normalized_key.endswith("token")
            )
            if contains_sensitive_name or is_token_credential:
                return f"{path}.{key}"
            nested_path = f"{path}.{key}"
            issue = _contains_sensitive_parameter_key(nested_value, nested_path)
            if issue:
                return issue
    elif isinstance(value, list):
        for index, nested_value in enumerate(value):
            issue = _contains_sensitive_parameter_key(nested_value, f"{path}[{index}]")
            if issue:
                return issue
    return None


def validate_run_metadata(metadata: Mapping[str, object], run_id: str) -> list[str]:
    """Validate required metadata fields and prevent credential-named parameters."""
    errors: list[str] = []
    missing = _REQUIRED_METADATA_FIELDS - metadata.keys()
    if missing:
        errors.append("missing metadata fields: " + ", ".join(sorted(missing)))
    unexpected = metadata.keys() - _REQUIRED_METADATA_FIELDS - _OPTIONAL_METADATA_FIELDS
    if unexpected:
        errors.append("unsupported metadata fields: " + ", ".join(sorted(unexpected)))

    if metadata.get("run_id") != run_id:
        errors.append("metadata run_id must match the output run_id")

    for field in ("model", "prompt_version"):
        value = metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"metadata {field} must be a non-empty string")

    prompt_hash = metadata.get("prompt_hash")
    if not isinstance(prompt_hash, str) or not _SHA256_PATTERN.fullmatch(prompt_hash):
        errors.append("metadata prompt_hash must be a 64-character SHA-256 hex digest")

    parameters = metadata.get("parameters")
    if not isinstance(parameters, Mapping):
        errors.append("metadata parameters must be an object")
    else:
        sensitive_path = _contains_sensitive_parameter_key(parameters)
        if sensitive_path:
            errors.append(f"metadata contains a sensitive parameter field: {sensitive_path}")
        try:
            json.dumps(parameters, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError):
            errors.append("metadata parameters must contain JSON-compatible finite values")

    run_date = metadata.get("run_date")
    if not isinstance(run_date, str):
        errors.append("metadata run_date must be an ISO 8601 timestamp with timezone")
    else:
        try:
            parsed_date = datetime.fromisoformat(run_date)
            if parsed_date.tzinfo is None or parsed_date.utcoffset() is None:
                errors.append("metadata run_date must include a timezone")
        except ValueError:
            errors.append("metadata run_date must be an ISO 8601 timestamp")

    condition = metadata.get("condition")
    if condition not in ("zero_shot_no_kb", "zero_shot_with_kb"):
        errors.append(
            'metadata condition must be "zero_shot_no_kb" or "zero_shot_with_kb"'
        )

    kb_hash = metadata.get("kb_hash")
    if condition == "zero_shot_with_kb":
        if not isinstance(kb_hash, str) or not _SHA256_PATTERN.fullmatch(kb_hash):
            errors.append(
                "metadata kb_hash must be a 64-character SHA-256 hex digest "
                "for the with-KB condition"
            )
    elif kb_hash is not None:
        errors.append("metadata kb_hash is only supported for the with-KB condition")

    try:
        json.dumps(metadata, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        errors.append("metadata must be JSON-compatible and contain finite numbers")

    return errors


def _write_atomically(path: Path, content: str) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def write_run(
    output_dir: Path,
    run_id: str,
    records: Iterable[Mapping[str, object]],
    metadata: Mapping[str, object],
    expected_paragraphs: Iterable[Mapping[str, object]] | None = None,
) -> tuple[Path, Path]:
    """Write validated JSONL results and metadata without overwriting an existing run."""
    if not isinstance(run_id, str) or not _RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("run_id may contain only letters, digits, dots, underscores, and hyphens")

    result_path = output_dir / f"{run_id}.jsonl"
    metadata_path = output_dir / f"{run_id}_meta.json"
    if result_path.exists() or metadata_path.exists():
        raise FileExistsError(f"run {run_id!r} already has an output file")

    result_records = list(records)
    errors = validate_translation_records(result_records, expected_paragraphs)
    errors.extend(validate_run_metadata(metadata, run_id))
    if errors:
        raise ValueError("invalid run data:\n- " + "\n- ".join(errors))

    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_content = "".join(
        json.dumps(
            {
                "paragraph_id": record["paragraph_id"],
                "source": record["source"],
                "translation": record["translation"],
            },
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
        for record in result_records
    )
    metadata_content = json.dumps(
        dict(metadata),
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ) + "\n"

    _write_atomically(result_path, jsonl_content)
    try:
        _write_atomically(metadata_path, metadata_content)
    except OSError:
        result_path.unlink(missing_ok=True)
        raise

    return result_path, metadata_path
