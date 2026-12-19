import json

from app.api.books import create_book, create_book_chapter, extract_book_chapter_context
from app.schemas.books import (
    BookChapterCreate,
    BookCreate,
    ContextExtractionRequest,
)
from app.services.translation import extract_chapter_context


class MockProvider:
    model_id = "mock-context-model"

    def __init__(self, response):
        self.response = response
        self.calls = []

    def translate(self, system_prompt, prompt, **options):
        self.calls.append((system_prompt, prompt, options))
        return self.response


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
