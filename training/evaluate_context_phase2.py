"""Evaluate context-following translation and run the post-generation check."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.context import SHARED_TRANSLATION_SYSTEM_PROMPT, build_context_prompt
from app.services.evaluation import (
    address_accuracy,
    export_manual_csv,
    output_is_flagged,
    post_check,
    retry_needed,
    strip_speaker_tags,
    term_accuracy,
)

SYSTEM_PROMPT = SHARED_TRANSLATION_SYSTEM_PROMPT


def read_jsonl(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"Line {line_number} must be a JSON object")
            rows.append(row)
            if limit is not None and len(rows) >= limit:
                break
    return rows


def render_prompt(row: dict[str, Any]) -> str:
    context = row.get("context", {})
    if not isinstance(context, dict):
        raise ValueError(f"Row {row.get('id')} context must be an object")
    return build_context_prompt(
        row["source"],
        register=row["register"],
        characters=context.get("characters"),
        address=context.get("address"),
        terms=context.get("terms"),
        previous=context.get("previous"),
    )


def ollama_translate(
    base_url: str,
    model: str,
    prompt: str,
    *,
    timeout: float,
    temperature: float = 0.0,
) -> tuple[str, str | None]:
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": temperature,
                "num_ctx": 8192,
                "num_predict": 1024,
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Ollama request failed for model {model!r}: {exc}") from exc
    content = payload.get("message", {}).get("content") if isinstance(payload, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(f"Ollama returned an empty translation for model {model!r}")
    done_reason = payload.get("done_reason") if isinstance(payload, dict) else None
    return content.strip(), done_reason if isinstance(done_reason, str) else None


def _request_translation(
    index: int,
    total: int,
    row_id: str,
    base_url: str,
    model: str,
    prompt: str,
    timeout: float,
) -> tuple[str | None, str | None, str | None]:
    print(f"[{index}/{total}] {row_id}", flush=True)
    started_at = time.monotonic()
    try:
        output, done_reason = ollama_translate(
            base_url, model, prompt, timeout=timeout
        )
    except (
        RuntimeError,
        TimeoutError,
        urllib.error.URLError,
        json.JSONDecodeError,
        OSError,
    ) as exc:
        elapsed = time.monotonic() - started_at
        print(f"elapsed {elapsed:.2f}s", flush=True)
        return None, None, str(exc)
    elapsed = time.monotonic() - started_at
    print(f"elapsed {elapsed:.2f}s", flush=True)
    return output, done_reason, None


def _write_reports(
    output_path: Path,
    rows: list[dict[str, Any]],
    reports_by_id: dict[str, dict[str, Any]],
) -> None:
    serialized = [
        json.dumps(reports_by_id[row["id"]], ensure_ascii=False)
        for row in rows
        if row["id"] in reports_by_id
    ]
    temporary_path = output_path.with_name(output_path.name + ".tmp")
    temporary_path.write_text("\n".join(serialized) + ("\n" if serialized else ""), encoding="utf-8")
    temporary_path.replace(output_path)


def _metric_valid(report: dict[str, Any]) -> bool:
    check = report.get("post_check", {})
    return not report.get("error") and not output_is_flagged(check)


def _summarize(rows: list[dict[str, Any]], reports_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    report_rows = [reports_by_id[row["id"]] for row in rows]
    term_correct = term_checked = address_correct = address_checked = 0
    pairs: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
    for row, report in zip(rows, report_rows):
        if _metric_valid(report):
            correct, checked = term_accuracy(report["output"], row["context"])
            term_correct += correct
            term_checked += checked
            correct, checked = address_accuracy(report["output"], row["context"])
            address_correct += correct
            address_checked += checked
        else:
            term_checked += sum(
                "=" in term
                for term in row["context"].get("terms", [])
                if isinstance(term, str)
            )
            _, checked = address_accuracy(report["output"], row["context"])
            address_checked += checked
        if row.get("pair_id"):
            pairs.setdefault(row["pair_id"], []).append((row, report))
    pair_flip = sum(
        1
        for pair in pairs.values()
        if len(pair) == 2
        and all(_metric_valid(report)
                and not report["post_check"].get("term_miss", False)
                and not report["post_check"].get("address_miss", False)
                for row, report in pair)
    )
    pair_checked = sum(1 for pair in pairs.values() if len(pair) == 2)
    failures = sum(bool(report.get("error")) for report in report_rows)
    return {
        "model": report_rows[0].get("model") if report_rows else None,
        "samples": len(report_rows),
        "failures": failures,
        "failure_rate": failures / len(report_rows) if report_rows else 0.0,
        "term_accuracy": term_correct / term_checked if term_checked else None,
        "address_accuracy": address_correct / address_checked if address_checked else None,
        "pair_flip": pair_flip / pair_checked if pair_checked else None,
        "pronoun_omission": sum(report["post_check"]["pronoun_omission"] for report in report_rows) / len(report_rows),
        "noise_insertion": sum(report["post_check"]["must_not_present"] for report in report_rows) / len(report_rows),
        "tag_echo": sum(report["post_check"].get("tag_echo", False) for report in report_rows) / len(report_rows),
        "untranslated_english": sum(report["post_check"].get("untranslated_english", False) for report in report_rows) / len(report_rows),
        "non_latin_leakage": sum(report["post_check"].get("non_latin_leakage", False) for report in report_rows) / len(report_rows),
        "context_card_copy": sum(report["post_check"].get("context_card_copy", False) for report in report_rows) / len(report_rows),
        "cjk_leakage": sum(report["post_check"]["cjk_leakage"] for report in report_rows) / len(report_rows),
        "sentence_count_mismatch": sum(report["post_check"]["sentence_count_mismatch"] for report in report_rows) / len(report_rows),
        "human_flagged": sum(report["human_review"] == "pending" for report in report_rows),
    }


def _rescore(
    rows: list[dict[str, Any]], output_path: Path, manual_path: Path
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    reports_by_id = {report["id"]: report for report in read_jsonl(output_path)}
    missing = [row["id"] for row in rows if row["id"] not in reports_by_id]
    if missing:
        raise ValueError(f"Saved output is missing rows: {', '.join(missing)}")
    for row in rows:
        report = reports_by_id[row["id"]]
        check = post_check(
            row["source"], report.get("output", ""), context=row["context"],
            must=row.get("must", []), must_not=row.get("must_not", []),
        )
        truncated = bool(report.get("truncated")) or "truncated" in str(report.get("error", "")).lower()
        check["truncated"] = truncated
        check["request_error"] = bool(report.get("error"))
        report["post_check"] = check
        report["human_review"] = "pending" if report.get("error") or retry_needed(check) or check.get("context_card_copy") else "not_required"
    _write_reports(output_path, rows, reports_by_id)
    report_rows = [reports_by_id[row["id"]] for row in rows]
    export_manual_csv(manual_path, report_rows)
    return reports_by_id, _summarize(rows, reports_by_id)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-file", type=Path, required=True)
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL_BASE", "qwen2.5:3b-instruct"))
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "experiments" / "runs" / "phase2.jsonl")
    parser.add_argument("--manual-csv", type=Path, default=PROJECT_ROOT / "experiments" / "runs" / "phase2_manual.csv")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--rescore", action="store_true", help="Rebuild metrics from saved outputs without calling Ollama")
    args = parser.parse_args()

    rows = read_jsonl(args.test_file, args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)

    if args.rescore:
        _, summary = _rescore(rows, args.output, args.manual_csv)
        summary_path = args.output.with_suffix(".summary.json")
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Rescored saved outputs from {args.output}")
        print(f"Wrote metric summary to {summary_path}")
        print(f"Wrote manual review CSV to {args.manual_csv}")
        return

    reports_by_id: dict[str, dict[str, Any]] = {}
    if args.output.exists():
        for report in read_jsonl(args.output):
            if "id" not in report:
                raise ValueError(f"Existing output row has no id: {args.output}")
            reports_by_id[report["id"]] = report

    for index, row in enumerate(rows, start=1):
        row_id = row["id"]
        existing_report = reports_by_id.get(row_id)
        if existing_report is not None and not existing_report.get("error"):
            continue

        prompt = render_prompt(row)
        context = row["context"]
        errors: list[str] = []
        output, done_reason, error = _request_translation(
            index,
            len(rows),
            row_id,
            args.ollama_url,
            args.model,
            prompt,
            args.timeout,
        )
        attempts = 1
        if error:
            errors.append(error)
            output = ""
        check = post_check(
            row["source"],
            output,
            context=context,
            must=row.get("must", []),
            must_not=row.get("must_not", []),
        )
        truncated = done_reason == "length"

        if not errors and not truncated and retry_needed(check):
            retry_prompt = prompt + "\n\nCorrections required: " + ", ".join(
                key for key, failed in check.items() if failed
            )
            retry_output, retry_reason, retry_error = _request_translation(
                index,
                len(rows),
                row_id,
                args.ollama_url,
                args.model,
                retry_prompt,
                args.timeout,
            )
            attempts = 2
            if retry_error:
                errors.append(retry_error)
            else:
                output = retry_output or ""
                done_reason = retry_reason
                truncated = done_reason == "length"
                check = post_check(
                    row["source"],
                    output,
                    context=context,
                    must=row.get("must", []),
                    must_not=row.get("must_not", []),
                )

        if truncated:
            errors.append("Ollama output truncated (done_reason=length)")
        check["truncated"] = truncated
        check["request_error"] = bool(errors)
        report = {
            "id": row_id,
            "pair_id": row.get("pair_id"),
            "model": args.model,
            "attempts": attempts,
            "source": row["source"],
            "target": row["target"],
            "output": output,
            "post_check": check,
            "human_review": "pending" if errors or retry_needed(check) or check.get("context_card_copy") else "not_required",
        }
        if errors:
            report["error"] = "; ".join(errors)
        reports_by_id[row_id] = report
        _write_reports(args.output, rows, reports_by_id)

    _write_reports(args.output, rows, reports_by_id)
    report_rows = [reports_by_id[row["id"]] for row in rows]
    export_manual_csv(args.manual_csv, report_rows)
    summary = _summarize(rows, reports_by_id)
    summary_path = args.output.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote JSONL report to {args.output}")
    print(f"Wrote metric summary to {summary_path}")
    print(f"Wrote manual review CSV to {args.manual_csv}")


if __name__ == "__main__":
    main()
