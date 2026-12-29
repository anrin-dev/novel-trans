from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from training.phase3_tooling import (
    baseline30_names,
    build_model_prompt,
    merge_approved_rows,
    parse_model_output,
    read_review_csv,
    target_issues,
    validate_merged_rows,
    write_review_csv,
)


class Phase3ToolingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixtures = [
            {"id": "fake-1", "register": "classic_fantasy", "pair_id": "pair-1", "contrast_side": "A", "tagged": True, "context": {"characters": ["Ari (female)", "Bram (male)"], "address": "Ari>Bram = ta/nguoi"}, "source": "", "target": "O lai day.", "source_must": ["watchtower"], "required_speaker_tag": "[Ari>Bram]", "must": [], "must_not": []},
            {"id": "fake-2", "register": "classic_fantasy", "pair_id": "pair-1", "contrast_side": "B", "tagged": True, "expected_source": "[Ari>Bram] The watchtower burns. The gate shakes.", "context": {"characters": ["Ari (female)", "Bram (male)"], "address": "Ari>Bram = toi/ban"}, "source": "[Ari>Bram] The watchtower burns. The gate shakes.", "target": "O lai day.", "source_must": ["watchtower"], "required_speaker_tag": "[Ari>Bram]", "must": [], "must_not": []},
            {"id": "fake-3", "register": "modern_scifi", "pair_id": None, "contrast_side": None, "context": {"characters": ["Nora (female)", "Ivo (male)"], "address": "Nora>Ivo = toi/ban"}, "source": "", "target": "Mo cua.", "source_must": ["airlock"], "required_speaker_tag": "[Nora>Ivo]", "must": [], "must_not": []},
        ]

    def test_fixture_prompt_and_strict_model_output(self):
        prompt = build_model_prompt(self.fixtures[0])
        self.assertNotIn('"pair_id":', prompt)
        self.assertIn("address: Ari>Bram = ta/nguoi", prompt)
        self.assertIn("Write a new English source", prompt)
        parsed_a = parse_model_output(json.dumps({"source": "The watchtower burns. The gate shakes.", "target": "O lai day."}), self.fixtures[0])
        parsed_b = parse_model_output(json.dumps({"source": parsed_a["source"], "target": "O lai day."}), self.fixtures[1], expected_source=parsed_a["source"], seen_sources=[parsed_a["source"]])
        self.assertEqual(parsed_a["source"], parsed_b["source"])
        self.assertIn("Copy side A source exactly", build_model_prompt({**self.fixtures[1], "expected_source": parsed_a["source"]}))

    def test_fixture_auto_rejects_tags_non_latin_and_missing_forms(self):
        self.assertIn("speaker tag", " ".join(target_issues("[A>B] Di.", must=["day"])))
        self.assertIn("non-Latin", " ".join(target_issues("你好", must=[])))
        self.assertIn("missing required forms", " ".join(target_issues("Mo cua.", must=["cua khoang"])))
        valid = json.dumps({"source": "The watchtower burns. The gate shakes.", "target": "O lai day."})
        with self.assertRaisesRegex(ValueError, "source missing English glossary"):
            parse_model_output(json.dumps({"source": "Stay here. The gate shakes.", "target": "O lai day."}), self.fixtures[0])
        untagged = parse_model_output(
            '<think>brief reasoning</think>\n```json\n{"source":"The watchtower burns. The gate shakes.","target":"O lai day."}\n```\ntrailing text',
            self.fixtures[0],
        )
        self.assertEqual(untagged["source"], "[Ari>Bram] The watchtower burns. The gate shakes.")
        parse_model_output(valid, self.fixtures[0])
        with self.assertRaisesRegex(ValueError, "duplicates another row"):
            parse_model_output(valid, self.fixtures[0], seen_sources=["[Ari>Bram] The watchtower burns. The gate shakes."])

    def test_baseline_name_leak_uses_whole_words(self):
        self.assertEqual(target_issues("The beacon glows.", blocked_names=["bea"]), [])
        self.assertIn("blocked baseline30 name leakage", " ".join(target_issues("Bea arrives.", blocked_names=["bea"])))

    def test_fixture_bom_review_merge_and_baseline_name_block(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            review_path = write_review_csv(self.fixtures, root / "review.csv")
            self.assertTrue(review_path.read_bytes().startswith(b"\xef\xbb\xbf"))
            decisions = read_review_csv(review_path)
            decisions["fake-2"]["status"] = "reject"
            baseline = root / "baseline30.jsonl"
            baseline.write_text(json.dumps({"context": {"characters": ["Ari (female)"]}}) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "baseline30"):
                merge_approved_rows([{**self.fixtures[0], "target": "Ari den day."}], {"fake-1": {"status": "approve", "edited_source": "", "edited_target": "Ari den day.", "notes": ""}}, blocked_names=baseline30_names(baseline))
            merged = merge_approved_rows(self.fixtures, decisions, blocked_names=baseline30_names(baseline))
            self.assertEqual([row["id"] for row in merged], ["fake-1", "fake-3"])
            self.assertEqual(validate_merged_rows(merged), [])

    def test_contrast_ids_have_unique_side_suffixes(self):
        from training.phase3_tooling import build_pilot_specs

        rows = build_pilot_specs([], expected_size=30)
        self.assertEqual([row["id"] for row in rows[:2]], ["pilot-01a", "pilot-01b"])


if __name__ == "__main__":
    unittest.main()
