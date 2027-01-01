import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.chapters import create_chapter
from app.api.chapters import router as chapters_router
from app.api.books import (
    create_book,
    create_book_chapter,
    delete_book,
    delete_book_chapter,
    list_books,
)
from app.db.database import get_db_connection
from app.schemas.books import BookChapterCreate, BookCreate
from app.main import app
from app.schemas.chapter import ChapterCreate, ChapterResponse


def test_db_connection_creates_missing_database_directory(tmp_path):
    db_path = tmp_path / "database" / "nested" / "novel.sqlite3"

    connection = get_db_connection(db_path)
    try:
        assert db_path.is_file()
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'chapters'"
        ).fetchone() is not None
    finally:
        connection.close()


def test_create_chapter_success(test_db):
    """Test creating a chapter and saving it to SQLite."""
    payload = ChapterCreate(
        title="Chapter 1: The Beginning",
        text="Once upon a time in a distant kingdom...",
    )
    response = create_chapter(payload=payload, db=test_db)

    assert isinstance(response, ChapterResponse)
    assert response.id == 1
    assert response.title == "Chapter 1: The Beginning"
    assert response.text == "Once upon a time in a distant kingdom..."

    # Direct SQLite persistence verification
    cursor = test_db.cursor()
    cursor.execute("SELECT id, title, text, created_at FROM chapters WHERE id = ?", (response.id,))
    row = cursor.fetchone()

    assert row is not None
    assert row["id"] == 1
    assert row["title"] == "Chapter 1: The Beginning"
    assert row["text"] == "Once upon a time in a distant kingdom..."
    assert row["created_at"] is not None


def test_create_multiple_chapters(test_db):
    """Test creating multiple chapters sequentially and verify auto-increment IDs."""
    ch1 = create_chapter(ChapterCreate(title="Chapter 1", text="Text 1"), db=test_db)
    ch2 = create_chapter(ChapterCreate(title="Chapter 2", text="Text 2"), db=test_db)

    assert ch1.id == 1
    assert ch2.id == 2

    cursor = test_db.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM chapters")
    count = cursor.fetchone()["count"]
    assert count == 2


def test_chapter_create_validation_empty_fields():
    """Test validation errors when title or text are empty strings."""
    with pytest.raises(ValidationError):
        ChapterCreate(title="", text="Valid text")

    with pytest.raises(ValidationError):
        ChapterCreate(title="Valid title", text="")


def test_chapter_create_validation_missing_fields():
    """Test validation errors when title or text are missing."""
    with pytest.raises(ValidationError):
        ChapterCreate.model_validate({"title": "Only title"})

    with pytest.raises(ValidationError):
        ChapterCreate.model_validate({"text": "Only text"})


def test_chapters_route_registered_in_app():
    """Verify POST /chapters endpoint is registered on the FastAPI app."""
    openapi_schema = app.openapi()
    assert "/chapters" in openapi_schema["paths"]
    assert "post" in openapi_schema["paths"]["/chapters"]


def test_chapters_route_registered_in_router():
    """Verify POST /chapters is registered on the chapters router."""
    matching_routes = [
        route
        for route in chapters_router.routes
        if getattr(route, "path", None) == "/chapters"
        and "POST" in getattr(route, "methods", set())
    ]
    assert len(matching_routes) == 1
    book_chapter_paths = app.openapi()["paths"]["/books/{book_id}/chapters/{chapter_id}"]
    assert "delete" in book_chapter_paths


@pytest.mark.parametrize("delete_index", [0, 1, 2], ids=["first", "middle", "last"])
def test_delete_book_chapter_renumbers_remaining_chapters(test_db, delete_index):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapters = [
        create_book_chapter(
            book_id=book["id"],
            payload=BookChapterCreate(
                chapter_number=index,
                title=f"Chapter {index}",
                source_text=f"Source {index}",
            ),
            db=test_db,
        )
        for index in range(1, 4)
    ]

    response = delete_book_chapter(
        book_id=book["id"],
        chapter_id=chapters[delete_index]["id"],
        db=test_db,
    )

    assert response.status_code == 204
    remaining = test_db.execute(
        "SELECT id, chapter_number FROM book_chapters WHERE book_id = ? "
        "ORDER BY chapter_number",
        (book["id"],),
    ).fetchall()
    assert [row["chapter_number"] for row in remaining] == list(
        range(1, len(chapters))
    )
    assert chapters[delete_index]["id"] not in [row["id"] for row in remaining]


def test_delete_book_chapter_returns_404_for_missing_book_or_chapter(test_db):
    with pytest.raises(HTTPException) as missing_book:
        delete_book_chapter(book_id=999, chapter_id=999, db=test_db)
    assert missing_book.value.status_code == 404

    book = create_book(BookCreate(title="Novel"), db=test_db)
    with pytest.raises(HTTPException) as missing_chapter:
        delete_book_chapter(book_id=book["id"], chapter_id=999, db=test_db)
    assert missing_chapter.value.status_code == 404


def test_insert_book_chapter_at_position_shifts_following_chapters(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    for index in range(1, 4):
        create_book_chapter(
            book_id=book["id"],
            payload=BookChapterCreate(
                chapter_number=index,
                title=f"Chapter {index}",
                source_text=f"Source {index}",
            ),
            db=test_db,
        )

    inserted = create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(
            chapter_number=2,
            insert_at=2,
            title="Inserted Chapter",
            source_text="Inserted source",
        ),
        db=test_db,
    )

    assert inserted["chapter_number"] == 2
    rows = test_db.execute(
        "SELECT title, chapter_number FROM book_chapters WHERE book_id = ? "
        "ORDER BY chapter_number",
        (book["id"],),
    ).fetchall()
    assert [(row["chapter_number"], row["title"]) for row in rows] == [
        (1, "Chapter 1"),
        (2, "Inserted Chapter"),
        (3, "Chapter 2"),
        (4, "Chapter 3"),
    ]


def test_insert_book_chapter_rejects_out_of_range_without_renumbering(test_db):
    book = create_book(BookCreate(title="Novel"), db=test_db)
    chapter = create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(
            chapter_number=1,
            title="Chapter 1",
            source_text="Source 1",
        ),
        db=test_db,
    )

    with pytest.raises(HTTPException) as error:
        create_book_chapter(
            book_id=book["id"],
            payload=BookChapterCreate(
                chapter_number=2,
                insert_at=3,
                title="Out of range",
                source_text="Source",
            ),
            db=test_db,
        )

    assert error.value.status_code == 422
    row = test_db.execute(
        "SELECT id, chapter_number FROM book_chapters WHERE book_id = ?",
        (book["id"],),
    ).fetchone()
    assert (row["id"], row["chapter_number"]) == (chapter["id"], 1)


def test_list_books_reports_completed_chapter_count(test_db):
    book = create_book(BookCreate(title="Progress Novel"), db=test_db)
    ch1 = create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(chapter_number=1, title="Ch 1", source_text="Hello"),
        db=test_db,
    )
    create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(chapter_number=2, title="Ch 2", source_text="World"),
        db=test_db,
    )
    test_db.execute(
        "UPDATE book_chapters SET translated_text = 'Xin chào', translation_status = 'completed' WHERE id = ?",
        (ch1["id"],),
    )
    test_db.commit()

    books = list_books(db=test_db)
    assert len(books) == 1
    assert books[0]["chapter_count"] == 2
    assert books[0]["completed_chapter_count"] == 1
    assert books[0]["translation_status"] == "in_progress"


def test_delete_book_removes_book_and_chapters(test_db):
    book = create_book(BookCreate(title="Temp Novel"), db=test_db)
    create_book_chapter(
        book_id=book["id"],
        payload=BookChapterCreate(chapter_number=1, title="Ch 1", source_text="Hello"),
        db=test_db,
    )

    response = delete_book(book_id=book["id"], db=test_db)
    assert response.status_code == 204
    assert list_books(db=test_db) == []
    assert (
        test_db.execute(
            "SELECT COUNT(*) FROM book_chapters WHERE book_id = ?",
            (book["id"],),
        ).fetchone()[0]
        == 0
    )

    with pytest.raises(HTTPException) as error:
        delete_book(book_id=book["id"], db=test_db)
    assert error.value.status_code == 404
