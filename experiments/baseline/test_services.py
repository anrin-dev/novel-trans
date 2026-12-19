from __future__ import annotations

import csv
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from experiments.baseline.dataset_validation import (
    validate_paragraph_records,
    validate_translation_records,
)
from experiments.baseline.error_log import ERROR_LOG_HEADER, validate_error_log
from experiments.baseline.gemini_pilot import (
    _build_run_id,
    _compose_request_text,
    _generate_translation,
    _parse_translation,
)
from experiments.baseline.paragraphs import paragraph_records, split_paragraphs
from experiments.baseline.run_store import default_output_dir, sha256_text, write_run


class ParagraphServiceTests(unittest.TestCase):
    def test_splits_blank_lines_and_assigns_stable_ids(self):
        paragraphs = paragraph_records(
            "\r\nSynthetic first.\r\n \r\nSynthetic second.\r\n",
            chapter_id="sample_ch001",
        )

        self.assertEqual(
            paragraphs,
            [
                {"paragraph_id": "sample_ch001_p0001", "source": "Synthetic first."},
                {"paragraph_id": "sample_ch001_p0002", "source": "Synthetic second."},
            ],
        )

    def test_rejects_unsafe_chapter_id(self):
        with self.assertRaises(ValueError):
            split_paragraphs("Synthetic text.", chapter_id="../outside")


class DatasetValidationTests(unittest.TestCase):
    def test_reports_duplicate_or_empty_paragraphs(self):
        issues = validate_paragraph_records(
            [
                {"paragraph_id": "p1", "source": "Synthetic source."},
                {"paragraph_id": "p1", "source": ""},
            ]
        )

        self.assertTrue(any("duplicate paragraph_id" in issue for issue in issues))
        self.assertTrue(any("source must be a non-empty string" in issue for issue in issues))

    def test_requires_exact_source_mapping_and_complete_translations(self):
        expected = [
            {"paragraph_id": "p1", "source": "Synthetic source one."},
            {"paragraph_id": "p2", "source": "Synthetic source two."},
        ]
        translated = [
            {
                "paragraph_id": "p1",
                "source": "Altered source.",
                "translation": "Synthetic translated text.",
            }
        ]

        issues = validate_translation_records(translated, expected)

        self.assertTrue(any("source does not match" in issue for issue in issues))
        self.assertTrue(any("missing translation" in issue for issue in issues))


class GeminiPilotTests(unittest.TestCase):
    def test_builds_run_id_accepted_by_run_store(self):
        run_id = _build_run_id(
            "gemini-3.8-flash",
            "zero_shot_no_kb",
            datetime(2026, 11, 18, 1, 2, 3, tzinfo=UTC),
        )

        self.assertRegex(
            run_id,
            r"\Agemini_gemini-3-8-flash_zero_shot_no_kb_20261118T010203000000Z\Z",
        )

    def test_builds_kb_request_without_leaking_template_placeholders(self):
        request_text, prompt_version, _ = _compose_request_text(
            "zero_shot_with_kb",
            "[P0001] Synthetic source.",
            "Translate faithfully.\n\nSource:",
            (
                "Translate faithfully.\n\nKnowledge base\n\nCharacters:\n\n"
                "Relationships:\n\nVietnamese forms of address:\n\nSource:"
            ),
            "Characters:\n- Synthetic character.",
        )

        self.assertEqual(prompt_version, "with_kb_v0")
        self.assertIn("Characters:\n- Synthetic character.", request_text)
        self.assertNotIn("Relationships:\n\nVietnamese forms of address:", request_text)
        self.assertTrue(request_text.endswith("[P0001] Synthetic source."))

    def test_parses_complete_ordered_translation_markers(self):
        source = [
            {"paragraph_id": "sample_ch001_p0001", "source": "[P0001] First."},
            {"paragraph_id": "sample_ch001_p0002", "source": "[P0002] Second."},
        ]

        parsed = _parse_translation("[P0001] Một.\n\n[P0002] Hai.", source)

        self.assertEqual([row["translation"] for row in parsed], ["Một.", "Hai."])

    def test_rejects_missing_or_reordered_translation_markers(self):
        source = [
            {"paragraph_id": "sample_ch001_p0001", "source": "[P0001] First."},
            {"paragraph_id": "sample_ch001_p0002", "source": "[P0002] Second."},
        ]

        with self.assertRaisesRegex(ValueError, "exactly once"):
            _parse_translation("[P0002] Hai.\n\n[P0001] Một.", source)

    def test_sends_gemini_request_with_key_in_header_and_parses_text(self):
        response_body = {
            "candidates": [
                {"content": {"parts": [{"text": "[P0001] Synthetic translation."}]}}
            ]
        }
        with patch(
            "experiments.baseline.gemini_pilot.urllib.request.urlopen"
        ) as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(
                response_body
            ).encode("utf-8")

            output = _generate_translation(
                "synthetic-api-key",
                "gemini-3.8-flash",
                "Synthetic prompt.",
            )

        request = urlopen.call_args.args[0]
        headers = {name.lower(): value for name, value in request.header_items()}
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(output, "[P0001] Synthetic translation.")
        self.assertEqual(headers["x-goog-api-key"], "synthetic-api-key")
        self.assertIn("gemini-3.8-flash:generateContent", request.full_url)
        self.assertEqual(payload["generationConfig"]["temperature"], 0)

    def test_reports_timeout_without_automatic_retry(self):
        with patch(
            "experiments.baseline.gemini_pilot.urllib.request.urlopen",
            side_effect=TimeoutError,
        ) as urlopen:
            with self.assertRaisesRegex(RuntimeError, "check API usage before retrying"):
                _generate_translation(
                    "synthetic-api-key",
                    "gemini-3.8-flash",
                    "Synthetic prompt.",
                )

        urlopen.assert_called_once()


class RunStoreTests(unittest.TestCase):
    def _metadata(self, run_id: str) -> dict[str, object]:
        prompt = "Synthetic prompt for unit test."
        return {
            "run_id": run_id,
            "model": "synthetic/provider@version",
            "prompt_version": "prompt-v1",
            "prompt_hash": sha256_text(prompt),
            "parameters": {"temperature": 0, "max_output_tokens": 8192},
            "run_date": datetime.now(UTC).isoformat(),
            "condition": "zero_shot_no_kb",
        }

    def test_writes_jsonl_and_metadata_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = Path(temporary_directory) / "outputs"
            run_id = "test_run_001"
            paragraphs = [
                {"paragraph_id": "sample_ch001_p0001", "source": "Synthetic source."}
            ]
            translations = [
                {
                    "paragraph_id": "sample_ch001_p0001",
                    "source": "Synthetic source.",
                    "translation": "Synthetic translation.",
                }
            ]

            result_path, metadata_path = write_run(
                output_dir,
                run_id,
                translations,
                self._metadata(run_id),
                expected_paragraphs=paragraphs,
            )

            result = json.loads(result_path.read_text(encoding="utf-8").splitlines()[0])
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(result["paragraph_id"], paragraphs[0]["paragraph_id"])
            self.assertEqual(metadata["condition"], "zero_shot_no_kb")

            with self.assertRaises(FileExistsError):
                write_run(
                    output_dir,
                    run_id,
                    translations,
                    self._metadata(run_id),
                    expected_paragraphs=paragraphs,
                )

    def test_default_output_dir_points_to_ignored_baseline_output_folder(self):
        self.assertEqual(
            default_output_dir(),
            Path(__file__).resolve().parents[2] / "data" / "outputs" / "baseline",
        )

    def test_rejects_credential_named_metadata_fields(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            run_id = "test_run_002"
            metadata = self._metadata(run_id)
            metadata["parameters"] = {"api_key": "must-not-be-written"}

            with self.assertRaisesRegex(ValueError, "sensitive parameter field"):
                write_run(
                    Path(temporary_directory),
                    run_id,
                    [
                        {
                            "paragraph_id": "p1",
                            "source": "Synthetic source.",
                            "translation": "Synthetic translation.",
                        }
                    ],
                    metadata,
                )

    def test_rejects_access_token_metadata_but_allows_output_token_limit(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            run_id = "test_run_access_token"
            metadata = self._metadata(run_id)
            metadata["parameters"] = {"access_token": "must-not-be-written"}

            with self.assertRaisesRegex(ValueError, "sensitive parameter field"):
                write_run(
                    Path(temporary_directory),
                    run_id,
                    [
                        {
                            "paragraph_id": "p1",
                            "source": "Synthetic source.",
                            "translation": "Synthetic translation.",
                        }
                    ],
                    metadata,
                )

    def test_requires_kb_hash_for_with_kb_runs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            run_id = "test_run_with_kb"
            metadata = self._metadata(run_id)
            metadata["condition"] = "zero_shot_with_kb"
            records = [
                {
                    "paragraph_id": "p1",
                    "source": "Synthetic source.",
                    "translation": "Synthetic translation.",
                }
            ]

            with self.assertRaisesRegex(ValueError, "kb_hash"):
                write_run(
                    Path(temporary_directory),
                    run_id,
                    records,
                    metadata,
                )


class ErrorLogTests(unittest.TestCase):
    def test_template_header_is_exact_and_empty(self):
        template_path = Path(__file__).with_name("error_log_template.csv")
        with template_path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.reader(file)
            rows = list(reader)

        self.assertEqual(rows, [list(ERROR_LOG_HEADER)])
        self.assertEqual(validate_error_log(template_path), [])

    def test_rejects_unknown_error_type(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "errors.csv"
            with path.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=ERROR_LOG_HEADER)
                writer.writeheader()
                writer.writerow(
                    {
                        "run_id": "run1",
                        "paragraph_id": "p1",
                        "error_type": "automatic_score",
                        "severity": "medium",
                        "note": "",
                        "reviewer_id": "reviewer1",
                    }
                )

            issues = validate_error_log(path)
            self.assertTrue(any("unsupported error_type" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
