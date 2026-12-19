"""Run one Gemini translation pilot condition and persist its result locally."""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paragraphs import paragraph_records
from .run_store import (
    default_output_dir,
    sha256_text,
    validate_run_metadata,
    write_run,
)

DEFAULT_MODEL = "gemini-3.8-flash"
_MODEL_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_MARKER_PATTERN = re.compile(r"(?m)^\s*\[(P\d{4})\]\s*")
_CONDITIONS = ("zero_shot_no_kb", "zero_shot_with_kb")
_MAX_OUTPUT_TOKENS = 8192


def _read_api_key(project_root: Path) -> str:
    """Read the key from the process environment or the root .env without logging it."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key

    env_path = project_root / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            name, value = stripped.split("=", 1)
            if name.strip() != "GEMINI_API_KEY":
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            if value:
                return value

    raise RuntimeError(
        "GEMINI_API_KEY is missing. Set it in the process environment or "
        "in the project-root .env file."
    )


def _compose_request_text(
    condition: str,
    source_text: str,
    zero_shot_template: str,
    with_kb_template: str,
    kb_text: str | None,
) -> tuple[str, str, str]:
    if condition == "zero_shot_no_kb":
        template = zero_shot_template
        prompt_version = "zero_shot_v0"
    elif condition == "zero_shot_with_kb":
        if not kb_text or not kb_text.strip():
            raise ValueError("the with-KB condition requires a non-empty KB file")
        prefix, separator, suffix = with_kb_template.partition("Knowledge base")
        if not separator:
            raise ValueError("the with-KB prompt is missing its Knowledge base section")
        _, source_separator, source_suffix = suffix.partition("\nSource:")
        if not source_separator:
            raise ValueError("the with-KB prompt is missing its Source section")
        template = f"{prefix}Knowledge base\n{kb_text.strip()}\n\nSource:{source_suffix}"
        prompt_version = "with_kb_v0"
    else:
        raise ValueError(f"unsupported condition: {condition}")

    if "Source:" not in template:
        raise ValueError("the prompt template is missing its Source section")
    effective_prompt = template.rstrip()
    request_text = effective_prompt + "\n\n" + source_text.strip()
    return request_text, prompt_version, effective_prompt


def _parse_translation(
    output: str,
    source_records: list[dict[str, str]],
) -> list[dict[str, str]]:
    markers = list(_MARKER_PATTERN.finditer(output))
    expected_markers = [f"P{index:04d}" for index in range(1, len(source_records) + 1)]
    found_markers = [match.group(1) for match in markers]
    if found_markers != expected_markers:
        raise ValueError(
            "model output must contain each paragraph marker exactly once "
            "and in source order"
        )
    if output[: markers[0].start()].strip():
        raise ValueError("model output contains text before the first paragraph marker")

    translations: list[dict[str, str]] = []
    for index, match in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(output)
        translation = output[match.end() : end].strip()
        if not translation:
            raise ValueError(f"model output has an empty translation for {found_markers[index]}")
        source_record = source_records[index]
        translations.append(
            {
                "paragraph_id": source_record["paragraph_id"],
                "source": source_record["source"],
                "translation": translation,
            }
        )
    return translations


def _build_run_id(model: str, condition: str, run_date: datetime) -> str:
    model_slug = model.replace(".", "-")
    timestamp = run_date.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"gemini_{model_slug}_{condition}_{timestamp}"


def _generate_translation(
    api_key: str,
    model: str,
    request_text: str,
    timeout: int = 300,
) -> str:
    if not _MODEL_PATTERN.fullmatch(model):
        raise ValueError("model may contain only letters, digits, dots, underscores, and hyphens")
    if timeout <= 0:
        raise ValueError("timeout must be a positive number of seconds")

    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": request_text}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": _MAX_OUTPUT_TOKENS,
        },
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except TimeoutError as error:
        raise RuntimeError(
            "Timed out waiting for Gemini. The request may still have been "
            "processed; check API usage before retrying, then try a longer timeout."
        ) from error
    except urllib.error.HTTPError as error:
        detail = error.read(1000).decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Gemini API returned HTTP {error.code}: {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach Gemini API: {error.reason}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("Gemini API returned an invalid JSON response") from error

    if not isinstance(response_data, dict):
        raise RuntimeError("Gemini API response contains no translation candidate")
    candidates = response_data.get("candidates")
    if (
        not isinstance(candidates, list)
        or not candidates
        or not isinstance(candidates[0], dict)
    ):
        raise RuntimeError("Gemini API response contains no translation candidate")
    content = candidates[0].get("content")
    if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
        raise RuntimeError("Gemini API response contains no translation candidate")
    parts = content["parts"]
    output = "".join(
        part["text"]
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    )
    if not output.strip():
        raise RuntimeError("Gemini API returned an empty translation")
    return output


def run_pilot(
    condition: str,
    model: str = DEFAULT_MODEL,
    kb_path: Path | None = None,
    project_root: Path | None = None,
    output_dir: Path | None = None,
    timeout: int = 300,
) -> tuple[Path, Path]:
    if condition not in _CONDITIONS:
        raise ValueError(f"condition must be one of: {', '.join(_CONDITIONS)}")
    root = project_root or Path(__file__).resolve().parents[2]
    baseline_dir = root / "experiments" / "baseline"
    source_text = (baseline_dir / "sample_chapter.txt").read_text(encoding="utf-8")
    zero_shot_template = (baseline_dir / "prompts" / "zero_shot_v0.txt").read_text(
        encoding="utf-8"
    )
    with_kb_template = (baseline_dir / "prompts" / "with_kb_v0.txt").read_text(
        encoding="utf-8"
    )
    source_records = paragraph_records(source_text, chapter_id="sample_ch001")
    if not source_records:
        raise ValueError("sample chapter contains no paragraphs")

    kb_text: str | None = None
    if condition == "zero_shot_with_kb":
        if kb_path is None:
            raise ValueError("--kb-file is required for the with-KB condition")
        kb_text = kb_path.read_text(encoding="utf-8")
    elif kb_path is not None:
        raise ValueError("--kb-file is only valid for the with-KB condition")

    request_text, prompt_version, effective_prompt = _compose_request_text(
        condition,
        source_text,
        zero_shot_template,
        with_kb_template,
        kb_text,
    )
    api_key = _read_api_key(root)
    run_date = datetime.now(timezone.utc)
    run_id = _build_run_id(model, condition, run_date)
    metadata: dict[str, Any] = {
        "run_id": run_id,
        "model": f"google/{model}",
        "prompt_version": prompt_version,
        "prompt_hash": sha256_text(effective_prompt),
        "parameters": {
            "temperature": 0,
            "max_output_tokens": _MAX_OUTPUT_TOKENS,
        },
        "run_date": run_date.isoformat(),
        "condition": condition,
    }
    if kb_text is not None:
        metadata["kb_hash"] = sha256_text(kb_text.strip())

    destination = output_dir or default_output_dir()
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / f"{run_id}.jsonl"
    metadata_path = destination / f"{run_id}_meta.json"
    if result_path.exists() or metadata_path.exists():
        raise FileExistsError(f"run {run_id!r} already has an output file")
    metadata_errors = validate_run_metadata(metadata, run_id)
    if metadata_errors:
        raise ValueError("invalid run metadata:\n- " + "\n- ".join(metadata_errors))

    output = _generate_translation(api_key, model, request_text, timeout=timeout)
    records = _parse_translation(output, source_records)
    result_path, metadata_path = write_run(
        destination,
        run_id,
        records,
        metadata,
        expected_paragraphs=source_records,
    )
    return result_path, metadata_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run one Gemini pilot condition and save its result locally."
    )
    parser.add_argument("--condition", choices=_CONDITIONS, required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=300,
        help="seconds to wait for the Gemini response (default: 300)",
    )
    parser.add_argument(
        "--kb-file",
        type=Path,
        help="Reviewed UTF-8 KB text file; required for zero_shot_with_kb.",
    )
    args = parser.parse_args()
    result_path, metadata_path = run_pilot(
        condition=args.condition,
        model=args.model,
        kb_path=args.kb_file,
        timeout=args.timeout_seconds,
    )
    print(f"Saved translation: {result_path}")
    print(f"Saved metadata: {metadata_path}")


if __name__ == "__main__":
    main()
