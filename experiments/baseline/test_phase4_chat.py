"""Unit tests for Phase 4 chat dataset preparation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.context import SHARED_TRANSLATION_SYSTEM_PROMPT  # noqa: E402
from training.evaluate_context_phase2 import render_prompt  # noqa: E402
from training.prepare_phase4_chat import prepare_chat_dataset  # noqa: E402


def _fixture_rows() -> list[dict]:
    return [
        {
            "id": "p1a",
            "type": "address_contrast",
            "register": "classic_fantasy",
            "pair_id": "pair1",
            "tagged": True,
            "book": "fixture-book",
            "split": "train",
            "context": {
                "characters": ['Kael (nam, "hắn")', 'Lyra (nữ, "nàng")'],
                "address": "Kael>Lyra = ta/ngươi",
                "terms": ["Warden = Giám Ngục"],
            },
            "source": '[Kael>Lyra] "Wait for the Warden."',
            "target": '"Ngươi hãy đợi Giám Ngục."',
            "must": ["ngươi", "Giám Ngục"],
            "must_not": ["Warden"],
        },
        {
            "id": "p1b",
            "type": "address_contrast",
            "register": "classic_fantasy",
            "pair_id": "pair1",
            "tagged": True,
            "book": "fixture-book",
            "split": "train",
            "context": {
                "characters": ['Kael (nam, "hắn")', 'Lyra (nữ, "nàng")'],
                "address": "Kael>Lyra = anh/em",
                "terms": ["Warden = Giám Ngục"],
            },
            "source": '[Kael>Lyra] "Wait for the Warden."',
            "target": '"Em hãy đợi Giám Ngục."',
            "must": ["em", "Giám Ngục"],
            "must_not": ["Warden"],
        },
        {
            "id": "s1",
            "type": "style",
            "register": "modern_scifi",
            "pair_id": None,
            "tagged": False,
            "book": "fixture-book",
            "split": "train",
            "context": {
                "characters": ['Iris (nữ, "cô ấy")'],
                "address": "Iris>Dan = tôi/cậu",
            },
            "source": 'Iris sighed. "Check the relay, Dan."',
            "target": 'Iris thở dài. "Cậu kiểm tra bộ chuyển tiếp đi."',
            "must": ["cậu"],
            "must_not": [],
        },
    ]


class PreparePhase4ChatTests(unittest.TestCase):
    def test_exact_prompt_parity_and_utf8_preserved(self) -> None:
        rows = _fixture_rows()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "pilot.jsonl"
            src.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                encoding="utf-8",
            )
            out_dir = tmp_path / "phase4"
            meta = prepare_chat_dataset([src], out_dir=out_dir, val_ratio=0.33, seed=42)

            train_records = [
                json.loads(line)
                for line in (out_dir / "train_chat.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            val_records = [
                json.loads(line)
                for line in (out_dir / "val_chat.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            all_records = train_records + val_records
            self.assertEqual(len(all_records), 3)
            self.assertTrue(train_records and val_records)
            # Contrast pair pair1 must stay together in one split.
            train_pairs = {r["pair_id"] for r in train_records if r["pair_id"]}
            val_pairs = {r["pair_id"] for r in val_records if r["pair_id"]}
            self.assertFalse(train_pairs & val_pairs)

            by_id = {r["id"]: r for r in rows}
            for rec in all_records:
                orig = by_id[rec["id"]]
                msgs = rec["messages"]
                self.assertEqual(msgs[0]["role"], "system")
                self.assertEqual(msgs[0]["content"], SHARED_TRANSLATION_SYSTEM_PROMPT)
                self.assertEqual(msgs[1]["content"], render_prompt(orig))
                self.assertEqual(msgs[2]["content"], orig["target"])

            p1a = next(r for r in all_records if r["id"] == "p1a")
            self.assertIn("hắn", p1a["messages"][1]["content"])
            self.assertIn("Giám Ngục", p1a["messages"][2]["content"])
            self.assertTrue(meta["dry_run_warning"])

            zip_path = Path(meta["zip_path"])
            self.assertTrue(zip_path.exists())
            with zipfile.ZipFile(zip_path) as zf:
                self.assertEqual(
                    set(zf.namelist()), {"train_chat.jsonl", "val_chat.jsonl", "meta.json"}
                )

    def test_rejects_test_split_rows(self) -> None:
        bad = _fixture_rows()[0]
        bad["split"] = "test"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "bad.jsonl"
            src.write_text(json.dumps(bad, ensure_ascii=False) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "split='test'"):
                prepare_chat_dataset([src], out_dir=tmp_path / "out", val_ratio=0.5)

    def test_rejects_speaker_tag_in_target(self) -> None:
        bad = _fixture_rows()[0]
        bad["target"] = '[Kael>Lyra] "Ngươi hãy đợi."'
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "bad_tag.jsonl"
            src.write_text(json.dumps(bad, ensure_ascii=False) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "speaker tag"):
                prepare_chat_dataset([src], out_dir=tmp_path / "out", val_ratio=0.5)


if __name__ == "__main__":
    unittest.main()
