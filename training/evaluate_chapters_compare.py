"""Compare Sailor2-8B v1 vs v2 on real multi-paragraph chapter chunks (test_chapters.jsonl).

Resumable per-chunk JSONL outputs:
  - experiments/frozen_test/chapters_sailor2_8b_v1.jsonl
  - experiments/frozen_test/chapters_sailor2_8b_v2.jsonl
Summary JSON:
  - experiments/frozen_test/chapters_v1_vs_v2_summary.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.context import (  # noqa: E402
    SHARED_TRANSLATION_SYSTEM_PROMPT,
    build_context_prompt,
)
from app.services.evaluation import (  # noqa: E402
    _contains_whole_term,
    address_accuracy,
    has_cjk_leakage,
    has_context_card_copy,
    has_non_latin_leakage,
    has_tag_echo,
    has_untranslated_english,
    term_accuracy,
)

INVENTED_LIST_RE = re.compile(r"^\s*\d+\.\s+")
LABEL_PREFIX_RE = re.compile(r"^\s*(?:dịch|bản dịch|translation)\s*:", re.IGNORECASE)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )
    tmp.replace(path)


def non_empty_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def starts_with_quote(text: str) -> bool:
    return text.strip().startswith(('"', "“", "‘"))


def has_enclosing_narration_quote(src: str, out: str) -> bool:
    src_lines = non_empty_lines(src)
    out_lines = non_empty_lines(out)
    if len(src_lines) != len(out_lines):
        return False
    for sl, ol in zip(src_lines, out_lines):
        if not starts_with_quote(sl):
            t = ol.strip()
            if len(t) >= 2 and t.startswith(('"', "“")) and t.endswith(('"', "”")):
                return True
    return False


def scoped_term_accuracy(source: str, output: str, context: dict[str, Any]) -> tuple[int, int]:
    terms = context.get("terms") or []
    correct = checked = 0
    for item in terms:
        if not isinstance(item, str) or "=" not in item:
            continue
        cleaned = re.sub(r"^\[[a-z0-9_-]+\]\s*", "", item.strip(), flags=re.IGNORECASE)
        src_term, tgt_term = (p.strip() for p in cleaned.split("=", 1))
        if not src_term or not tgt_term:
            continue
        if _contains_whole_term(source, src_term):
            checked += 1
            if _contains_whole_term(output, tgt_term):
                correct += 1
    return correct, checked


def call_ollama(base_url: str, model: str, user_prompt: str, timeout: float = 300.0) -> tuple[str, str | None]:
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": SHARED_TRANSLATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "options": {
                "temperature": 0.0,
                "num_ctx": 8192,
                "num_predict": 2048,
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Ollama request failed for {model!r}: {exc}") from exc
    content = payload.get("message", {}).get("content") if isinstance(payload, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(f"Ollama returned empty content for {model!r}")
    done_reason = payload.get("done_reason") if isinstance(payload, dict) else None
    return content.strip(), done_reason if isinstance(done_reason, str) else None


def score_chunk(row: dict[str, Any], output: str, done_reason: str | None, error: str | None) -> dict[str, Any]:
    src = row["source"]
    ctx = row.get("context") or {}
    src_lines = non_empty_lines(src)
    out_lines = non_empty_lines(output)
    st_ok, st_tot = scoped_term_accuracy(src, output, ctx)
    at_ok, at_tot = term_accuracy(output, ctx)
    aa_ok, aa_tot = address_accuracy(output, ctx)
    invented_num = any(
        INVENTED_LIST_RE.search(ol) for ol in out_lines
    ) and not any(INVENTED_LIST_RE.search(sl) for sl in src_lines)
    label_pref = any(LABEL_PREFIX_RE.search(ol) for ol in out_lines)
    len_ratio = (len(output) / len(src)) if src else 0.0
    return {
        "error": bool(error),
        "truncated": done_reason == "length",
        "term_correct_scoped": st_ok,
        "term_total_scoped": st_tot,
        "term_correct_all": at_ok,
        "term_total_all": at_tot,
        "addr_correct": aa_ok,
        "addr_total": aa_tot,
        "src_lines": len(src_lines),
        "out_lines": len(out_lines),
        "line_count_exact": len(src_lines) == len(out_lines),
        "abs_line_diff": abs(len(src_lines) - len(out_lines)),
        "len_ratio": round(len_ratio, 3),
        "untranslated_english": has_untranslated_english(src, output),
        "cjk_leakage": has_cjk_leakage(output),
        "non_latin_leakage": has_non_latin_leakage(output),
        "tag_echo": has_tag_echo(output),
        "context_card_copy": has_context_card_copy(output, ctx),
        "invented_numbering": invented_num,
        "label_prefix": label_pref,
        "enclosing_narration_quotes": has_enclosing_narration_quote(src, output),
    }


def summarize_model(label: str, model: str, reports: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(reports)
    if n == 0:
        return {"label": label, "model": model, "chunks": 0}
    m_list = [r["metrics"] for r in reports]
    st_ok = sum(m["term_correct_scoped"] for m in m_list)
    st_tot = sum(m["term_total_scoped"] for m in m_list)
    at_ok = sum(m["term_correct_all"] for m in m_list)
    at_tot = sum(m["term_total_all"] for m in m_list)
    aa_ok = sum(m["addr_correct"] for m in m_list)
    aa_tot = sum(m["addr_total"] for m in m_list)
    ratios = [m["len_ratio"] for m in m_list if not m["error"]]
    latencies = [r.get("latency_s", 0.0) for r in reports if not m_list[reports.index(r)]["error"]]
    return {
        "label": label,
        "model": model,
        "chunks": n,
        "failures": sum(m["error"] for m in m_list),
        "truncated": sum(m["truncated"] for m in m_list),
        "term_accuracy_scoped": round(st_ok / st_tot, 4) if st_tot else None,
        "term_scoped_counts": f"{st_ok}/{st_tot}",
        "term_accuracy_all": round(at_ok / at_tot, 4) if at_tot else None,
        "term_all_counts": f"{at_ok}/{at_tot}",
        "address_accuracy": round(aa_ok / aa_tot, 4) if aa_tot else None,
        "address_counts": f"{aa_ok}/{aa_tot}",
        "line_count_exact": sum(m["line_count_exact"] for m in m_list),
        "mean_abs_line_diff": round(sum(m["abs_line_diff"] for m in m_list) / n, 3),
        "min_len_ratio": round(min(ratios), 3) if ratios else None,
        "avg_len_ratio": round(sum(ratios) / len(ratios), 3) if ratios else None,
        "untranslated_english": sum(m["untranslated_english"] for m in m_list),
        "cjk_leakage": sum(m["cjk_leakage"] for m in m_list),
        "non_latin_leakage": sum(m["non_latin_leakage"] for m in m_list),
        "tag_echo": sum(m["tag_echo"] for m in m_list),
        "context_card_copy": sum(m["context_card_copy"] for m in m_list),
        "invented_numbering": sum(m["invented_numbering"] for m in m_list),
        "label_prefix": sum(m["label_prefix"] for m in m_list),
        "enclosing_narration_quotes": sum(m["enclosing_narration_quotes"] for m in m_list),
        "avg_latency_s": round(sum(latencies) / len(latencies), 2) if latencies else None,
    }


def run_model(
    *,
    label: str,
    model: str,
    rows: list[dict[str, Any]],
    out_path: Path,
    base_url: str,
    timeout: float,
) -> list[dict[str, Any]]:
    by_id = {r["id"]: r for r in read_jsonl(out_path)}
    for idx, row in enumerate(rows, start=1):
        rid = row["id"]
        if rid in by_id and not by_id[rid].get("error"):
            # Re-score existing output safely in case metrics evolved
            by_id[rid]["metrics"] = score_chunk(row, by_id[rid]["output"], by_id[rid].get("done_reason"), None)
            continue
        ctx = row.get("context") or {}
        prompt = build_context_prompt(
            row["source"],
            register=row["register"],
            characters=ctx.get("characters"),
            address=ctx.get("address"),
            terms=ctx.get("terms"),
            previous=ctx.get("previous"),
        )
        print(f"[{label}] {idx}/{len(rows)} {rid}", flush=True)
        t0 = time.monotonic()
        err: str | None = None
        output = ""
        done_reason: str | None = None
        try:
            output, done_reason = call_ollama(base_url, model, prompt, timeout=timeout)
        except Exception as exc:
            err = str(exc)
        elapsed = round(time.monotonic() - t0, 2)
        metrics = score_chunk(row, output, done_reason, err)
        rec: dict[str, Any] = {
            "id": rid,
            "book": row.get("book"),
            "register": row.get("register"),
            "model": model,
            "done_reason": done_reason,
            "latency_s": elapsed,
            "source": row["source"],
            "output": output,
            "metrics": metrics,
        }
        if err:
            rec["error"] = err
        by_id[rid] = rec
        ordered = [by_id[r["id"]] for r in rows if r["id"] in by_id]
        write_jsonl_atomic(out_path, ordered)
        print(
            f"  -> {elapsed}s | lines {metrics['src_lines']}->{metrics['out_lines']} "
            f"| ratio={metrics['len_ratio']} | term={metrics['term_correct_scoped']}/{metrics['term_total_scoped']} "
            f"| addr={metrics['addr_correct']}/{metrics['addr_total']} | en={metrics['untranslated_english']} "
            f"| err={bool(err)}",
            flush=True,
        )
    ordered = [by_id[r["id"]] for r in rows]
    write_jsonl_atomic(out_path, ordered)
    return ordered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-file", type=Path, default=PROJECT_ROOT / "data/eval/test_chapters.jsonl")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "experiments/frozen_test")
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--v1-model", default="noveltrans-sailor2-8b:q4_k_m")
    parser.add_argument("--v2-model", default="noveltrans-sailor2-8b-v2:q5_k_m")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    rows = read_jsonl(args.test_file)
    print(f"Loaded {len(rows)} chapter chunks from {args.test_file}")

    v1_reports = run_model(
        label="Sailor2-8B v1",
        model=args.v1_model,
        rows=rows,
        out_path=args.out_dir / "chapters_sailor2_8b_v1.jsonl",
        base_url=args.ollama_url,
        timeout=args.timeout,
    )
    v2_reports = run_model(
        label="Sailor2-8B v2",
        model=args.v2_model,
        rows=rows,
        out_path=args.out_dir / "chapters_sailor2_8b_v2.jsonl",
        base_url=args.ollama_url,
        timeout=args.timeout,
    )

    summary = {
        "test_file": str(args.test_file),
        "chunks": len(rows),
        "v1": summarize_model("Sailor2-8B v1", args.v1_model, v1_reports),
        "v2": summarize_model("Sailor2-8B v2", args.v2_model, v2_reports),
    }
    summary_path = args.out_dir / "chapters_v1_vs_v2_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Wrote {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
