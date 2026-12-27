"""Evaluate Ollama translation models with corpus BLEU, chrF++, and latency."""

from __future__ import annotations

import argparse
import ast
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))

from app.services.context import SHARED_TRANSLATION_SYSTEM_PROMPT, build_context_prompt


DEFAULT_MODELS = ["llama3.1:8b", "novel-trans-qlora"]
SYSTEM_PROMPT = SHARED_TRANSLATION_SYSTEM_PROMPT


def _read_records(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number} of {path}") from exc
            if not all(isinstance(record.get(key), str) for key in ("source", "target")):
                raise ValueError(f"Line {line_number} must contain string 'source' and 'target' fields")
            records.append(record)
    if not records:
        raise ValueError(f"No evaluation records found in {path}")
    return records


def _ollama_translate(base_url: str, model: str, context: str, source: str, timeout: float) -> str:
    prompt = build_context_prompt(
        source,
        register="modern_scifi",
        previous="(none — first chunk)",
        context_text=context,
    )
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "options": {"temperature": 0},
        }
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
    try:
        content = payload["message"]["content"]
    except (KeyError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Ollama response for model {model!r}: {payload}") from exc
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(f"Ollama returned an empty translation for model {model!r}")
    return content.strip()


def _markdown_table(results: list[dict[str, Any]], count: int) -> str:
    rows = [
        "# Translation evaluation results",
        "",
        f"- Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- Test samples: {count}",
        "- Metrics: corpus BLEU and chrF++ (SacreBLEU); mean wall-clock latency per sample.",
        "",
        "| Model | BLEU | chrF++ | Avg. latency (s/sample) |",
        "|---|---:|---:|---:|",
    ]
    for result in results:
        rows.append(
            f"| {result['model']} | {result['bleu']:.2f} | {result['chrf++']:.2f} | "
            f"{result['latency']:.3f} |"
        )
    return "\n".join(rows) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", dest="models", help="Ollama model tag; repeat to compare")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--test-file", type=Path, default=Path(__file__).parent / "data" / "test.jsonl")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "eval_results.md")
    parser.add_argument("--timeout", type=float, default=300.0, help="Per-request timeout in seconds")
    args = parser.parse_args()
    models = args.models or DEFAULT_MODELS

    try:
        from sacrebleu.metrics import BLEU, CHRF
    except ImportError as exc:
        raise SystemExit("Missing dependency: install with `pip install sacrebleu`") from exc

    records = _read_records(args.test_file)
    references = [record["target"] for record in records]
    results = []
    for model in models:
        hypotheses = []
        elapsed = 0.0
        for index, record in enumerate(records, start=1):
            started = time.perf_counter()
            hypotheses.append(
                _ollama_translate(
                    args.ollama_url,
                    model,
                    record.get("context", ""),
                    record["source"],
                    args.timeout,
                )
            )
            elapsed += time.perf_counter() - started
            if index % 25 == 0 or index == len(records):
                print(f"{model}: translated {index}/{len(records)}")
        results.append(
            {
                "model": model,
                "bleu": BLEU().corpus_score(hypotheses, [references]).score,
                "chrf++": CHRF(word_order=2).corpus_score(hypotheses, [references]).score,
                "latency": elapsed / len(records),
            }
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(_markdown_table(results, len(records)), encoding="utf-8")
    print(f"Wrote evaluation table to {args.output}")


if __name__ == "__main__":
    main()
