import importlib.util
import json
import sys
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "training" / "evaluate_context_phase2.py"
SPEC = importlib.util.spec_from_file_location("evaluate_context_phase2", SCRIPT_PATH)
EVALUATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVALUATOR)


def test_timeout_is_saved_as_failure_and_resume_skips_completed_rows(tmp_path, monkeypatch):
    input_path = tmp_path / "input.jsonl"
    output_path = tmp_path / "results.jsonl"
    manual_path = tmp_path / "manual.csv"
    rows = [
        {
            "id": f"sample-{index}",
            "register": "modern_scifi",
            "context": {},
            "source": "Hello.",
            "target": "Xin chào.",
            "must": [],
            "must_not": [],
        }
        for index in (1, 2)
    ]
    input_path.write_text(
        "\n".join(json.dumps(row) for row in rows),
        encoding="utf-8",
    )
    calls = []

    def fake_translate(_base_url, _model, _prompt, *, timeout):
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("fake timeout")
        return "Xin chào.", "stop"

    monkeypatch.setattr(EVALUATOR, "ollama_translate", fake_translate)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "evaluate_context_phase2.py",
            "--test-file",
            str(input_path),
            "--output",
            str(output_path),
            "--manual-csv",
            str(manual_path),
        ],
    )

    EVALUATOR.main()

    reports = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    summary = json.loads(output_path.with_suffix(".summary.json").read_text(encoding="utf-8"))
    assert len(reports) == 2
    assert reports[0]["error"] == "fake timeout"
    assert summary["samples"] == 2
    assert summary["failures"] == 1
    assert len(manual_path.read_text(encoding="utf-8-sig").splitlines()) == 3

    EVALUATOR.main()

    resumed = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    resumed_summary = json.loads(
        output_path.with_suffix(".summary.json").read_text(encoding="utf-8")
    )
    assert len(calls) == 3
    assert len(resumed) == 2
    assert all("error" not in report for report in resumed)
    assert resumed_summary["failures"] == 0


def test_rescore_rebuilds_saved_reports_without_ollama(tmp_path, monkeypatch):
    input_path = tmp_path / "input.jsonl"
    output_path = tmp_path / "results.jsonl"
    manual_path = tmp_path / "manual.csv"
    row = {
        "id": "saved-1",
        "register": "classic_fantasy",
        "context": {"address": "A>B = ta/ngÆ°Æ¡i"},
        "source": "You should leave.",
        "target": "NgÆ°Æ¡i nÃªn Ä‘i.",
        "must": [],
        "must_not": [],
    }
    input_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    output_path.write_text(json.dumps({
        "id": "saved-1", "model": "offline", "source": row["source"],
        "target": row["target"], "output": "Ta nÃªn Ä‘i, ngÆ°Æ¡i.",
    }) + "\n", encoding="utf-8")

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("rescore must not call Ollama")

    monkeypatch.setattr(EVALUATOR, "ollama_translate", fail_if_called)
    monkeypatch.setattr(sys, "argv", [
        "evaluate_context_phase2.py", "--test-file", str(input_path),
        "--output", str(output_path), "--manual-csv", str(manual_path), "--rescore",
    ])

    EVALUATOR.main()

    report = json.loads(output_path.read_text(encoding="utf-8"))
    summary = json.loads(output_path.with_suffix(".summary.json").read_text(encoding="utf-8"))
    assert report["post_check"]["tag_echo"] is False
    assert summary["samples"] == 1
    assert manual_path.exists()
