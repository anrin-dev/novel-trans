import asyncio

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.books import (
    create_book,
    create_book_chapter,
    export_book_translation,
    stream_book_chapter_translation,
    translate_book_chapter,
    update_book_chapter_translation,
)
from app.schemas.books import BookChapterCreate, BookChapterTranslationUpdate, BookCreate
from app.services.translation import TranslationService
from app.services.translation_provider import TranslationStreamChunk


def _create_chapter(db, book_id, number, title, source):
    return create_book_chapter(
        book_id=book_id,
        payload=BookChapterCreate(
            chapter_number=number,
            title=title,
            source_text=source,
            context_notes=f"Notes for {title}",
        ),
        db=db,
    )


def test_manual_translation_edit_preserves_source_and_context(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = _create_chapter(
        test_db,
        book["id"],
        1,
        "Chapter One",
        "Original English source.",
    )
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch ban đầu.", chapter["id"]),
    )
    test_db.commit()

    updated = update_book_chapter_translation(
        book_id=book["id"],
        chapter_id=chapter["id"],
        payload=BookChapterTranslationUpdate(
            translated_text="Bản dịch đã biên tập.\nGiữ nguyên đoạn văn.",
        ),
        db=test_db,
    )

    saved = test_db.execute(
        """
        SELECT source_text, context_notes, translated_text, translation_status
        FROM book_chapters WHERE id = ?
        """,
        (chapter["id"],),
    ).fetchone()
    assert updated["translated_text"] == "Bản dịch đã biên tập.\nGiữ nguyên đoạn văn."
    assert saved["source_text"] == "Original English source."
    assert saved["context_notes"] == "Notes for Chapter One"
    assert saved["translated_text"] == "Bản dịch đã biên tập.\nGiữ nguyên đoạn văn."
    assert saved["translation_status"] == "completed"


def test_manual_translation_edit_requires_existing_translation(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = _create_chapter(test_db, book["id"], 1, "Chapter One", "Source.")

    with pytest.raises(HTTPException) as error:
        update_book_chapter_translation(
            book_id=book["id"],
            chapter_id=chapter["id"],
            payload=BookChapterTranslationUpdate(translated_text="Bản dịch."),
            db=test_db,
        )

    assert error.value.status_code == 409
    saved = test_db.execute(
        "SELECT translated_text, source_text, context_notes FROM book_chapters WHERE id = ?",
        (chapter["id"],),
    ).fetchone()
    assert saved["translated_text"] is None
    assert saved["source_text"] == "Source."
    assert saved["context_notes"] == "Notes for Chapter One"


def test_manual_translation_rejects_blank_content():
    with pytest.raises(ValidationError):
        BookChapterTranslationUpdate(translated_text=" \n ")


def test_late_sync_completion_does_not_overwrite_manual_edit(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = _create_chapter(
        test_db,
        book["id"],
        1,
        "Chapter One",
        "Original source.",
    )
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch cũ.", chapter["id"]),
    )
    test_db.commit()

    class ManualEditDuringTranslation:
        model_id = "local/race-test"

        def translate(self, system_prompt, user_prompt):
            update_book_chapter_translation(
                book_id=book["id"],
                chapter_id=chapter["id"],
                payload=BookChapterTranslationUpdate(
                    translated_text="Bản dịch thủ công.",
                ),
                db=test_db,
            )
            return "Bản dịch AI đến muộn."

    with pytest.raises(HTTPException) as error:
        translate_book_chapter(
            book_id=book["id"],
            chapter_id=chapter["id"],
            db=test_db,
            service=TranslationService(provider=ManualEditDuringTranslation()),
        )

    saved = test_db.execute(
        "SELECT translated_text, translation_status, revision FROM book_chapters WHERE id = ?",
        (chapter["id"],),
    ).fetchone()
    assert error.value.status_code == 409
    assert saved["translated_text"] == "Bản dịch thủ công."
    assert saved["translation_status"] == "completed"
    assert saved["revision"] == 1


def test_late_stream_completion_does_not_overwrite_manual_edit(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = _create_chapter(
        test_db,
        book["id"],
        1,
        "Chapter One",
        "Original source.",
    )
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch cũ.", chapter["id"]),
    )
    test_db.commit()

    class ManualEditDuringStream:
        model_id = "local/race-test"

        def stream(self, system_prompt, user_prompt):
            yield TranslationStreamChunk(text="Bản dịch AI ")
            update_book_chapter_translation(
                book_id=book["id"],
                chapter_id=chapter["id"],
                payload=BookChapterTranslationUpdate(
                    translated_text="Bản dịch thủ công.",
                ),
                db=test_db,
            )
            yield TranslationStreamChunk(text="đến muộn.", done=True)

    response = stream_book_chapter_translation(
        book_id=book["id"],
        chapter_id=chapter["id"],
        db=test_db,
        service=TranslationService(provider=ManualEditDuringStream()),
    )

    async def consume():
        return [event async for event in response.body_iterator]

    events = asyncio.run(consume())
    saved = test_db.execute(
        "SELECT translated_text, translation_status, revision FROM book_chapters WHERE id = ?",
        (chapter["id"],),
    ).fetchone()
    assert any("event: error" in event for event in events)
    assert saved["translated_text"] == "Bản dịch thủ công."
    assert saved["translation_status"] == "completed"
    assert saved["revision"] == 1


@pytest.mark.parametrize(
    ("file_format", "expected_extension", "expected_heading"),
    [
        ("txt", ".txt", "Chapter 1: First"),
        ("md", ".md", "## Chapter 1: First"),
    ],
)
def test_book_export_includes_only_completed_translations(
    test_db,
    file_format,
    expected_extension,
    expected_heading,
):
    book = create_book(BookCreate(title='A/B: "Novel"'), db=test_db)
    first = _create_chapter(test_db, book["id"], 1, "First", "First source.")
    second = _create_chapter(test_db, book["id"], 2, "Untranslated", "Second source.")
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch chương một.", first["id"]),
    )
    test_db.commit()

    response = export_book_translation(
        book_id=book["id"],
        db=test_db,
        chapter_id=None,
        file_format=file_format,
    )

    content = response.body.decode("utf-8")
    disposition = response.headers["content-disposition"]
    assert response.media_type == "text/plain"
    assert expected_extension in disposition
    assert "/" not in disposition.split("filename=")[-1].split(";")[0]
    assert expected_heading in content
    assert "Bản dịch chương một." in content
    assert "Second source." not in content
    assert "Bản gốc" not in content


def test_chapter_export_contains_only_the_selected_translation(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    first = _create_chapter(test_db, book["id"], 1, "First", "Source one.")
    second = _create_chapter(test_db, book["id"], 2, "Second", "Source two.")
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch một.", first["id"]),
    )
    test_db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed'
        WHERE id = ?
        """,
        ("Bản dịch hai.", second["id"]),
    )
    test_db.commit()

    response = export_book_translation(
        book_id=book["id"],
        db=test_db,
        chapter_id=second["id"],
        file_format="txt",
    )

    content = response.body.decode("utf-8")
    assert "Bản dịch hai." in content
    assert "Bản dịch một." not in content

