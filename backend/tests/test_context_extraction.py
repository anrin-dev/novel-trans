import json

from app.api.books import create_book, create_book_chapter, extract_book_chapter_context
from app.schemas.books import (
    BookChapterCreate,
    BookCreate,
    ContextExtractionRequest,
)
from app.services.translation import extract_chapter_context
from app.services.context import (
    SHARED_TRANSLATION_SYSTEM_PROMPT,
    build_context_prompt,
    validate_jsonl,
)


class MockProvider:
    model_id = "mock-context-model"

    def __init__(self, response):
        self.response = response
        self.calls = []

    def translate(self, system_prompt, prompt, **options):
        self.calls.append((system_prompt, prompt, options))
        return self.response


def test_shared_context_prompt_format():
    prompt = build_context_prompt(
        '[Kael>Lyra] "You should not be here."',
        register="classic_fantasy",
        characters=['Kael (nam, "hắn")', 'Lyra (nữ, "nàng")'],
        address="Kael>Lyra = ta/ngươi",
        terms=["Warden = Giám Ngục"],
        previous=["Lyra nhìn về phía cánh cổng."],
    )
    assert prompt.startswith("<context>\nregister: classic_fantasy\n")
    assert "address: Kael>Lyra = ta/ngươi" in prompt
    assert "previous: Lyra nhìn về phía cánh cổng." in prompt
    assert prompt.endswith('</context>\n<source>\n[Kael>Lyra] "You should not be here."\n</source>')


def test_rendered_prompt_preserves_vietnamese_pronouns_in_utf8():
    prompt = build_context_prompt(
        "You should not be here.",
        register="classic_fantasy",
        characters=['Kael (nam, "hắn")'],
        address="Kael>Lyra = ta/ngươi",
    )

    encoded_prompt = prompt.encode("utf-8")
    assert "hắn" in encoded_prompt.decode("utf-8")
    assert "ngươi" in encoded_prompt.decode("utf-8")


def test_shared_context_prompt_accepts_single_previous_sentence():
    prompt = build_context_prompt(
        "You should not be here.",
        register="classic_fantasy",
        previous="Lyra looked toward the gate.",
    )

    assert "previous: Lyra looked toward the gate." in prompt


def test_jsonl_validator_accepts_valid_pair_and_rejects_leakage(tmp_path):
    rows = [
        {"id": "a", "type": "address-contrast", "register": "classic_fantasy", "pair_id": "p1", "tagged": True, "book": "train-book", "split": "train", "context": {"characters": ["Kael"], "address": "ta/ngươi"}, "source": "Hello.", "target": "Chào.", "must": [], "must_not": []},
        {"id": "b", "type": "address-contrast", "register": "classic_fantasy", "pair_id": "p1", "tagged": True, "book": "train-book", "split": "train", "context": {"characters": ["Kael"], "address": "ta/nàng"}, "source": "Hello.", "target": "Chào nàng.", "must": [], "must_not": []},
        {"id": "c", "type": "heldout", "register": "modern_scifi", "pair_id": None, "tagged": False, "book": "new-book", "split": "test", "context": {"characters": ["Kael"]}, "source": "Go.", "target": "Đi.", "must": [], "must_not": []},
    ]
    path = tmp_path / "samples.jsonl"
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8")

    errors = validate_jsonl(path, expected_counts={"train": 2}, train_names=None, train_books=None)

    assert "train: expected 2 rows, got 2" not in errors
    assert any("character leakage" in error for error in errors)


def test_jsonl_validator_checks_train_type_and_register_counts(tmp_path):
    rows = [
        {"id": "a", "type": "address-contrast", "register": "classic_fantasy", "pair_id": None, "tagged": True, "book": "book", "split": "train", "context": {}, "source": "Hi.", "target": "Chào.", "must": [], "must_not": []},
        {"id": "b", "type": "address-contrast", "register": "classic_fantasy", "pair_id": None, "tagged": True, "book": "book", "split": "train", "context": {}, "source": "Bye.", "target": "Tạm biệt.", "must": [], "must_not": []},
    ]
    path = tmp_path / "counts.jsonl"
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
        encoding="utf-8",
    )

    errors = validate_jsonl(
        path,
        expected_type_counts={"address-contrast": 1, "term-contrast": 1},
        expected_register_counts={"classic_fantasy": 1, "modern_scifi": 1},
    )

    assert "train type 'address-contrast': expected 1 rows, got 2" in errors
    assert "train type 'term-contrast': expected 1 rows, got 0" in errors
    assert "train register 'classic_fantasy': expected 1 rows, got 2" in errors
    assert "train register 'modern_scifi': expected 1 rows, got 0" in errors


def test_jsonl_validator_rejects_speaker_tags_in_targets(tmp_path):
    row = {
        "id": "tagged-target",
        "type": "heldout",
        "register": "classic_fantasy",
        "pair_id": None,
        "tagged": True,
        "book": "heldout-book",
        "split": "test",
        "context": {},
        "source": '[Kael>Lyra] "Go."',
        "target": '[Kael>Lyra] "Đi đi."',
        "must": [],
        "must_not": [],
    }
    path = tmp_path / "tagged-target.jsonl"
    path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")

    errors = validate_jsonl(path)

    assert any("target must not contain a speaker tag" in error for error in errors)


def test_jsonl_validator_checks_heldout_names_and_books_against_val(tmp_path):
    rows = [
        {
            "id": "dev",
            "type": "sample",
            "register": "classic_fantasy",
            "pair_id": None,
            "tagged": False,
            "book": "heldout-book",
            "split": "val",
            "context": {"characters": ["Heldout Name"]},
            "source": "Hello.",
            "target": "Xin chào.",
            "must": [],
            "must_not": [],
        },
        {
            "id": "heldout",
            "type": "sample",
            "register": "classic_fantasy",
            "pair_id": None,
            "tagged": False,
            "book": "heldout-book",
            "split": "test",
            "context": {"characters": ["Heldout Name"]},
            "source": "Goodbye.",
            "target": "Tạm biệt.",
            "must": [],
            "must_not": [],
        },
    ]
    path = tmp_path / "leakage.jsonl"
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
        encoding="utf-8",
    )

    errors = validate_jsonl(path)

    assert any("character leakage" in error for error in errors)
    assert any("book leakage" in error for error in errors)


def test_extract_chapter_context_uses_json_options_and_existing_context():
    provider = MockProvider(
        json.dumps(
            {
                "characters": ["Mara Venn"],
                "relationships": ["Mara is Captain Ivo's commander"],
                "pronouns": ["Mara xưng tôi, gọi Ivo là cậu"],
                "glossary": ["airlock: cửa khóa khí"],
            }
        )
    )

    result = extract_chapter_context(
        "Mara spoke to Ivo beside the airlock.",
        {"characters": ["Ivo"], "glossary": ["storm: cơn bão"]},
        provider=provider,
    )

    assert result["characters"] == ["Mara Venn"]
    assert set(result) == {"characters", "relationships", "pronouns", "glossary"}
    assert provider.calls[0][2] == {"temperature": 0.1, "format": "json"}
    assert "storm: cơn bão" in provider.calls[0][1]


def test_extract_chapter_context_returns_empty_lists_for_invalid_json():
    result = extract_chapter_context("Source", provider=MockProvider("not json"))

    assert result == {
        "characters": [],
        "relationships": [],
        "pronouns": [],
        "glossary": [],
    }


def test_extract_book_chapter_context_uses_db_source_when_request_is_empty(test_db):
    provider = MockProvider(
        '{"characters": ["Mara"], "relationships": [], "pronouns": [], "glossary": []}'
    )
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(
            chapter_number=1,
            title="Chapter 1",
            source_text="Mara entered the station.",
        ),
        db=test_db,
    )

    result = extract_book_chapter_context(
        book_id=book["id"],
        chapter_id=chapter["id"],
        payload=ContextExtractionRequest(),
        db=test_db,
        service=type("Service", (), {"provider": provider})(),
    )

    assert result["characters"] == ["Mara"]
    assert "Mara entered the station." in provider.calls[0][1]
