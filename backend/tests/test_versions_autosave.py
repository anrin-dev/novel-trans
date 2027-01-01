import sqlite3

import pytest
from fastapi import HTTPException

from app.api.books import (
    create_book,
    create_book_chapter,
    get_chapter_version,
    list_chapter_versions,
    restore_chapter_version,
    update_book_chapter_translation,
)
from app.db.database import init_db
from app.schemas.books import (
    BookChapterCreate,
    BookChapterTranslationUpdate,
    BookCreate,
    ChapterVersionRestoreRequest,
)


def _seed_translated_chapter(db):
    book = create_book(BookCreate(title="Versioned Book"), db=db)
    ch = create_book_chapter(
        book["id"],
        BookChapterCreate(chapter_number=1, title="Ch 1", source_text="Hello world."),
        db=db,
    )
    db.execute(
        """
        UPDATE book_chapters
        SET translated_text = 'Bản AI đầu tiên.', translation_status = 'completed',
            model_id = 'test-model', prompt_version = 'v1', text_version = 1
        WHERE id = ?
        """,
        (ch["id"],),
    )
    db.execute(
        """
        INSERT INTO chapter_versions (chapter_id, book_id, translated_text, source, model_id, prompt_version)
        VALUES (?, ?, 'Bản AI đầu tiên.', 'ai', 'test-model', 'v1')
        """,
        (ch["id"], book["id"]),
    )
    db.commit()
    return book["id"], ch["id"]


def test_manual_save_autosave_coalesce_and_conflict(test_db):
    book_id, ch_id = _seed_translated_chapter(test_db)

    r1 = update_book_chapter_translation(
        book_id,
        ch_id,
        BookChapterTranslationUpdate(
            translated_text="Bản thủ công 1.", expected_text_version=1
        ),
        db=test_db,
    )
    assert r1["text_version"] == 2

    # Identical text does not insert a duplicate version
    r_dup = update_book_chapter_translation(
        book_id,
        ch_id,
        BookChapterTranslationUpdate(
            translated_text="Bản thủ công 1.", expected_text_version=2
        ),
        db=test_db,
    )
    assert r_dup["text_version"] == 3
    versions_after_dup = list_chapter_versions(book_id, ch_id, db=test_db)
    assert len(versions_after_dup) == 2

    # Two consecutive autosaves coalesce into one autosave row
    update_book_chapter_translation(
        book_id,
        ch_id,
        BookChapterTranslationUpdate(
            translated_text="Bản tự lưu 1.", autosave=True, expected_text_version=3
        ),
        db=test_db,
    )
    update_book_chapter_translation(
        book_id,
        ch_id,
        BookChapterTranslationUpdate(
            translated_text="Bản tự lưu 2.", autosave=True, expected_text_version=4
        ),
        db=test_db,
    )
    versions = list_chapter_versions(book_id, ch_id, db=test_db)
    assert len(versions) == 3
    assert versions[0]["source"] == "autosave"
    assert versions[0]["preview"] == "Bản tự lưu 2."

    # Stale expected_text_version returns 409 and leaves text unchanged
    with pytest.raises(HTTPException) as err:
        update_book_chapter_translation(
            book_id,
            ch_id,
            BookChapterTranslationUpdate(
                translated_text="Ghi đè cũ.", expected_text_version=1
            ),
            db=test_db,
        )
    assert err.value.status_code == 409
    assert (
        test_db.execute(
            "SELECT translated_text FROM book_chapters WHERE id = ?", (ch_id,)
        ).fetchone()[0]
        == "Bản tự lưu 2."
    )

    # Autosave while pending returns 409
    test_db.execute(
        "UPDATE book_chapters SET translation_status = 'pending' WHERE id = ?", (ch_id,)
    )
    test_db.commit()
    with pytest.raises(HTTPException) as err:
        update_book_chapter_translation(
            book_id,
            ch_id,
            BookChapterTranslationUpdate(
                translated_text="Tự lưu khi AI chạy.", autosave=True
            ),
            db=test_db,
        )
    assert err.value.status_code == 409


def test_restore_version_and_prune_limit(test_db):
    book_id, ch_id = _seed_translated_chapter(test_db)
    initial_versions = list_chapter_versions(book_id, ch_id, db=test_db)
    ai_version_id = initial_versions[0]["id"]

    detail = get_chapter_version(book_id, ch_id, ai_version_id, db=test_db)
    assert detail["translated_text"] == "Bản AI đầu tiên."

    r_edit = update_book_chapter_translation(
        book_id,
        ch_id,
        BookChapterTranslationUpdate(translated_text="Bản chỉnh sửa mới."),
        db=test_db,
    )
    curr_v = r_edit["text_version"]

    # Restore while pending -> 409
    test_db.execute(
        "UPDATE book_chapters SET translation_status = 'pending' WHERE id = ?", (ch_id,)
    )
    test_db.commit()
    with pytest.raises(HTTPException) as err:
        restore_chapter_version(
            book_id,
            ch_id,
            ai_version_id,
            ChapterVersionRestoreRequest(expected_text_version=curr_v),
            db=test_db,
        )
    assert err.value.status_code == 409

    test_db.execute(
        "UPDATE book_chapters SET translation_status = 'completed' WHERE id = ?", (ch_id,)
    )
    test_db.commit()

    # Restore with stale version -> 409
    with pytest.raises(HTTPException) as err:
        restore_chapter_version(
            book_id,
            ch_id,
            ai_version_id,
            ChapterVersionRestoreRequest(expected_text_version=0),
            db=test_db,
        )
    assert err.value.status_code == 409

    # Restore succeeds
    restored = restore_chapter_version(
        book_id,
        ch_id,
        ai_version_id,
        ChapterVersionRestoreRequest(expected_text_version=curr_v),
        db=test_db,
    )
    assert restored["translated_text"] == "Bản AI đầu tiên."
    assert restored["text_version"] == curr_v + 1

    versions = list_chapter_versions(book_id, ch_id, db=test_db)
    assert versions[0]["source"] == "restore"

    # Prune keeps at most 50 versions
    for i in range(60):
        update_book_chapter_translation(
            book_id,
            ch_id,
            BookChapterTranslationUpdate(translated_text=f"Phiên bản lặp #{i}"),
            db=test_db,
        )
    all_versions = list_chapter_versions(book_id, ch_id, db=test_db)
    assert len(all_versions) == 50


def test_legacy_migration_backfills_versions_idempotently(tmp_path):
    db_file = tmp_path / "legacy.sqlite3"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            context_notes TEXT NOT NULL DEFAULT '',
            genre TEXT NOT NULL DEFAULT 'general',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE book_chapters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            chapter_number INTEGER NOT NULL,
            title TEXT NOT NULL,
            source_text TEXT NOT NULL,
            context_notes TEXT NOT NULL DEFAULT '',
            translated_text TEXT,
            revision INTEGER NOT NULL DEFAULT 0,
            translation_status TEXT NOT NULL DEFAULT 'pending',
            model_id TEXT,
            prompt_version TEXT,
            translated_at TIMESTAMP,
            last_error TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO books (title) VALUES ('Legacy Novel');
        INSERT INTO book_chapters (book_id, chapter_number, title, source_text, translated_text, translation_status, model_id)
        VALUES (1, 1, 'Ch 1', 'Hello', 'Xin chào', 'completed', 'old-model');
        INSERT INTO book_chapters (book_id, chapter_number, title, source_text, translation_status)
        VALUES (1, 2, 'Ch 2', 'Pending', 'pending');
        """
    )
    conn.commit()

    init_db(conn)
    init_db(conn)

    book_cols = {r[1] for r in conn.execute("PRAGMA table_info(books)").fetchall()}
    ch_cols = {r[1] for r in conn.execute("PRAGMA table_info(book_chapters)").fetchall()}
    assert "author" in book_cols
    assert "text_version" in ch_cols

    book = conn.execute("SELECT title, author FROM books WHERE id = 1").fetchone()
    assert (book["title"], book["author"]) == ("Legacy Novel", "")

    ch = conn.execute(
        "SELECT translated_text, text_version FROM book_chapters WHERE id = 1"
    ).fetchone()
    assert (ch["translated_text"], ch["text_version"]) == ("Xin chào", 0)

    versions = conn.execute(
        "SELECT chapter_id, source, translated_text, model_id FROM chapter_versions"
    ).fetchall()
    assert len(versions) == 1
    assert (
        versions[0]["chapter_id"],
        versions[0]["source"],
        versions[0]["translated_text"],
        versions[0]["model_id"],
    ) == (1, "legacy", "Xin chào", "old-model")
    conn.close()
