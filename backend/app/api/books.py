import asyncio
import json
import re
import sqlite3
from dataclasses import asdict
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse

from app.db.database import get_db, renumber_book_chapters
from app.schemas.books import (
    BookChapterContextUpdate,
    BookChapterCreate,
    BookChapterResponse,
    ContextExtractionRequest,
    ContextExtractionResponse,
    BookContextResponse,
    BookContextUpdate,
    BookChapterTranslationUpdate,
    BookCreate,
    BookResponse,
    BookUpdate,
    ChapterVersionDetail,
    ChapterVersionRestoreRequest,
    ChapterVersionSummary,
    ImageDataUrlRequest,
)
from app.services.consistency import audit_book
from app.services.extraction import extract_chapter_context_fast
from app.services.images import ImageTooLargeError, decode_image_data_url
from app.services.versions import record_version
from app.services.translation import (
    PROMPT_VERSION,
    TranslationService,
    extract_chapter_context,
    _sanitize_translation_output,
)
from app.services.context import ContextLimitExceeded
from app.services.translation_provider import (
    LocalModelUnavailable,
    OllamaTranslationProvider,
    OpenAICompatibleTranslationProvider,
    TranslationProviderError,
)

router = APIRouter(prefix="/books", tags=["books"])


def get_translation_service() -> TranslationService:
    return TranslationService()


def _book_row_to_response(row: sqlite3.Row) -> dict:
    data = dict(row)
    cover_updated_at = data.pop("cover_updated_at", None)
    data["author"] = data.get("author") or ""
    data["cover_url"] = (
        f"/books/{data['id']}/cover?v={quote(str(cover_updated_at), safe='')}"
        if cover_updated_at
        else None
    )
    return data


_BOOK_SUMMARY_SELECT = """
    SELECT
        b.*,
        MAX(bc.updated_at) AS cover_updated_at,
        COUNT(c.id) AS chapter_count,
        COALESCE(
            SUM(CASE WHEN c.translation_status = 'completed' THEN 1 ELSE 0 END),
            0
        ) AS completed_chapter_count,
        MAX(c.updated_at) AS last_updated_at,
        CASE
            WHEN COUNT(c.id) = 0 THEN 'empty'
            WHEN SUM(CASE WHEN c.translation_status = 'completed' THEN 1 ELSE 0 END)
                = COUNT(c.id) THEN 'completed'
            WHEN SUM(CASE WHEN c.translation_status = 'completed' THEN 1 ELSE 0 END) > 0
                THEN 'in_progress'
            ELSE 'untranslated'
        END AS translation_status
    FROM books AS b
    LEFT JOIN book_chapters AS c ON c.book_id = b.id
    LEFT JOIN book_covers AS bc ON bc.book_id = b.id
"""


def _fetch_book_summary(db: sqlite3.Connection, book_id: int) -> dict | None:
    row = db.execute(
        f"{_BOOK_SUMMARY_SELECT} WHERE b.id = ? GROUP BY b.id",
        (book_id,),
    ).fetchone()
    return _book_row_to_response(row) if row is not None else None


@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
def create_book(
    payload: BookCreate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    cursor = db.execute(
        "INSERT INTO books (title, author, genre) VALUES (?, ?, ?)",
        (payload.title.strip(), payload.author.strip(), payload.genre),
    )
    db.commit()
    return _fetch_book_summary(db, int(cursor.lastrowid))


@router.get("", response_model=list[BookResponse])
def list_books(db: Annotated[sqlite3.Connection, Depends(get_db)]):
    rows = db.execute(
        f"""
        {_BOOK_SUMMARY_SELECT}
        GROUP BY b.id
        ORDER BY COALESCE(MAX(c.updated_at), b.created_at) DESC, b.id DESC
        """
    ).fetchall()
    return [_book_row_to_response(row) for row in rows]


@router.patch("/{book_id}", response_model=BookResponse)
def update_book(
    book_id: int,
    payload: BookUpdate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    existing = db.execute(
        "SELECT title, author, genre FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )
    title = payload.title.strip() if payload.title is not None else existing["title"]
    author = (
        payload.author.strip() if payload.author is not None else existing["author"]
    )
    genre = payload.genre if payload.genre is not None else existing["genre"]
    db.execute(
        "UPDATE books SET title = ?, author = ?, genre = ? WHERE id = ?",
        (title, author, genre, book_id),
    )
    db.commit()
    return _fetch_book_summary(db, book_id)


@router.put("/{book_id}/cover", response_model=BookResponse)
def upload_book_cover(
    book_id: int,
    payload: ImageDataUrlRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )
    try:
        mime, data = decode_image_data_url(payload.data_url)
    except ImageTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    db.execute(
        """
        INSERT INTO book_covers (book_id, mime, data, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(book_id) DO UPDATE SET
            mime = excluded.mime,
            data = excluded.data,
            updated_at = CURRENT_TIMESTAMP
        """,
        (book_id, mime, sqlite3.Binary(data)),
    )
    db.commit()
    return _fetch_book_summary(db, book_id)


@router.delete("/{book_id}/cover", status_code=status.HTTP_204_NO_CONTENT)
def delete_book_cover(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )
    db.execute("DELETE FROM book_covers WHERE book_id = ?", (book_id,))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{book_id}/cover")
def get_book_cover(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    row = db.execute(
        "SELECT mime, data FROM book_covers WHERE book_id = ?",
        (book_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cover not found",
        )
    return Response(
        content=bytes(row["data"]),
        media_type=row["mime"],
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.get("/{book_id}/consistency")
def get_book_consistency(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    report = audit_book(db, book_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )
    return report


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found",
            )
        db.execute("DELETE FROM chapter_versions WHERE book_id = ?", (book_id,))
        db.execute("DELETE FROM book_covers WHERE book_id = ?", (book_id,))
        db.execute("DELETE FROM book_chapters WHERE book_id = ?", (book_id,))
        db.execute("DELETE FROM books WHERE id = ?", (book_id,))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{book_id}/context", response_model=BookContextResponse)
def get_book_context(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    row = db.execute(
        "SELECT id, context_notes FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    return dict(row)


@router.patch("/{book_id}/context", response_model=BookContextResponse)
def update_book_context(
    book_id: int,
    payload: BookContextUpdate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    cursor = db.execute(
        "UPDATE books SET context_notes = ? WHERE id = ?",
        (payload.context_notes.strip(), book_id),
    )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    db.commit()
    row = db.execute(
        "SELECT id, context_notes FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    return dict(row)


@router.post(
    "/{book_id}/chapters",
    response_model=BookChapterResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_book_chapter(
    book_id: int,
    payload: BookChapterCreate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found",
            )
        chapter_number = payload.chapter_number
        if payload.insert_at is not None:
            existing = db.execute(
                "SELECT id FROM book_chapters WHERE book_id = ? ORDER BY chapter_number",
                (book_id,),
            ).fetchall()
            if payload.insert_at > len(existing) + 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="insert_at must be within the chapter list or immediately after it.",
                )
            renumber_book_chapters(
                db,
                book_id,
                [row["id"] for row in existing],
                insert_at=payload.insert_at,
            )
            chapter_number = payload.insert_at
        cursor = db.execute(
            """
            INSERT INTO book_chapters
                (book_id, chapter_number, title, source_text, context_notes, revision)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (
                book_id,
                chapter_number,
                payload.title.strip(),
                payload.source_text,
                payload.context_notes.strip(),
            ),
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except sqlite3.IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This book already has a chapter with that number.",
        ) from error
    except Exception:
        db.rollback()
        raise
    row = db.execute(
        "SELECT * FROM book_chapters WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    return dict(row)


@router.get("/{book_id}/chapters", response_model=list[BookChapterResponse])
def list_book_chapters(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    rows = db.execute(
        """
        SELECT * FROM book_chapters
        WHERE book_id = ?
        ORDER BY chapter_number
        """,
        (book_id,),
    ).fetchall()
    return [dict(row) for row in rows]


@router.post(
    "/{book_id}/chapters/{chapter_id}/extract-context",
    response_model=ContextExtractionResponse,
)
def extract_book_chapter_context(
    book_id: int,
    chapter_id: int,
    payload: ContextExtractionRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    service: Annotated[TranslationService, Depends(get_translation_service)],
):
    row = db.execute(
        """
        SELECT c.source_text, b.context_notes AS book_context_notes, b.genre
        FROM book_chapters AS c
        JOIN books AS b ON b.id = c.book_id
        WHERE c.id = ? AND c.book_id = ?
        """,
        (chapter_id, book_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found in this book",
        )
    source_text = (
        payload.source_text.strip()
        if payload.source_text and payload.source_text.strip()
        else row["source_text"]
    )
    existing_ctx = {"context_notes": row["book_context_notes"] or ""}
    if isinstance(
        service.provider,
        (OllamaTranslationProvider, OpenAICompatibleTranslationProvider),
    ):
        return extract_chapter_context_fast(
            source_text,
            existing_ctx,
            fallback_provider=service.provider,
            genre=row["genre"] or "general",
        )
    return extract_chapter_context(
        source_text,
        existing_ctx,
        provider=service.provider,
    )


@router.delete(
    "/{book_id}/chapters/{chapter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_book_chapter(
    book_id: int,
    chapter_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found",
            )
        chapter = db.execute(
            "SELECT id FROM book_chapters WHERE id = ? AND book_id = ?",
            (chapter_id, book_id),
        ).fetchone()
        if chapter is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found in this book",
            )
        db.execute(
            "DELETE FROM chapter_versions WHERE chapter_id = ? AND book_id = ?",
            (chapter_id, book_id),
        )
        db.execute(
            "DELETE FROM book_chapters WHERE id = ? AND book_id = ?",
            (chapter_id, book_id),
        )
        remaining_ids = db.execute(
            "SELECT id FROM book_chapters WHERE book_id = ? ORDER BY chapter_number",
            (book_id,),
        ).fetchall()
        renumber_book_chapters(db, book_id, [row["id"] for row in remaining_ids])
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{book_id}/chapters/{chapter_id}/context", response_model=BookChapterResponse)
def update_book_chapter_context(
    book_id: int,
    chapter_id: int,
    payload: BookChapterContextUpdate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    cursor = db.execute(
        """
        UPDATE book_chapters
        SET context_notes = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND book_id = ?
        """,
        (payload.context_notes, chapter_id, book_id),
    )
    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found in this book",
        )
    db.commit()
    row = db.execute(
        "SELECT * FROM book_chapters WHERE id = ?",
        (chapter_id,),
    ).fetchone()
    return dict(row)


@router.patch(
    "/{book_id}/chapters/{chapter_id}/translation",
    response_model=BookChapterResponse,
)
def update_book_chapter_translation(
    book_id: int,
    chapter_id: int,
    payload: BookChapterTranslationUpdate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            """
            SELECT translated_text, translation_status, text_version
            FROM book_chapters
            WHERE id = ? AND book_id = ?
            """,
            (chapter_id, book_id),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found in this book",
            )
        if row["translated_text"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Translate this chapter before saving a manual edit.",
            )
        if payload.autosave and row["translation_status"] == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Đang dịch bằng AI — tạm dừng tự lưu.",
            )
        current_version = int(row["text_version"] or 0)
        if (
            payload.expected_text_version is not None
            and payload.expected_text_version != current_version
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Bản dịch đã thay đổi ở nơi khác (phiên bản {current_version}). "
                    "Tải lại trước khi lưu."
                ),
            )

        db.execute(
            """
            UPDATE book_chapters
            SET translated_text = ?, translation_status = 'completed',
                text_version = text_version + 1,
                last_error = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND book_id = ?
            """,
            (payload.translated_text, chapter_id, book_id),
        )
        record_version(
            db,
            chapter_id=chapter_id,
            book_id=book_id,
            translated_text=payload.translated_text,
            source="autosave" if payload.autosave else "manual",
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    updated = db.execute(
        "SELECT * FROM book_chapters WHERE id = ? AND book_id = ?",
        (chapter_id, book_id),
    ).fetchone()
    return dict(updated)


def _version_summary(row: sqlite3.Row) -> dict:
    text = row["translated_text"] or ""
    return {
        "id": row["id"],
        "chapter_id": row["chapter_id"],
        "source": row["source"],
        "model_id": row["model_id"],
        "prompt_version": row["prompt_version"],
        "char_count": len(text),
        "preview": text[:160],
        "created_at": row["created_at"],
    }


@router.get(
    "/{book_id}/chapters/{chapter_id}/versions",
    response_model=list[ChapterVersionSummary],
)
def list_chapter_versions(
    book_id: int,
    chapter_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    exists = db.execute(
        "SELECT 1 FROM book_chapters WHERE id = ? AND book_id = ?",
        (chapter_id, book_id),
    ).fetchone()
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found in this book",
        )
    rows = db.execute(
        """
        SELECT id, chapter_id, source, model_id, prompt_version, translated_text, created_at
        FROM chapter_versions
        WHERE chapter_id = ? AND book_id = ?
        ORDER BY id DESC
        """,
        (chapter_id, book_id),
    ).fetchall()
    return [_version_summary(row) for row in rows]


@router.get(
    "/{book_id}/chapters/{chapter_id}/versions/{version_id}",
    response_model=ChapterVersionDetail,
)
def get_chapter_version(
    book_id: int,
    chapter_id: int,
    version_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    row = db.execute(
        """
        SELECT id, chapter_id, source, model_id, prompt_version, translated_text, created_at
        FROM chapter_versions
        WHERE id = ? AND chapter_id = ? AND book_id = ?
        """,
        (version_id, chapter_id, book_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found for this chapter",
        )
    return {**_version_summary(row), "translated_text": row["translated_text"]}


@router.post(
    "/{book_id}/chapters/{chapter_id}/versions/{version_id}/restore",
    response_model=BookChapterResponse,
)
def restore_chapter_version(
    book_id: int,
    chapter_id: int,
    version_id: int,
    payload: ChapterVersionRestoreRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        chapter = db.execute(
            """
            SELECT translation_status, text_version
            FROM book_chapters
            WHERE id = ? AND book_id = ?
            """,
            (chapter_id, book_id),
        ).fetchone()
        if chapter is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found in this book",
            )
        if chapter["translation_status"] == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Đang dịch bằng AI — không thể khôi phục lúc này.",
            )
        current_version = int(chapter["text_version"] or 0)
        if (
            payload.expected_text_version is not None
            and payload.expected_text_version != current_version
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Bản dịch đã thay đổi ở nơi khác (phiên bản {current_version}). "
                    "Tải lại trước khi khôi phục."
                ),
            )
        version = db.execute(
            """
            SELECT translated_text, model_id, prompt_version
            FROM chapter_versions
            WHERE id = ? AND chapter_id = ? AND book_id = ?
            """,
            (version_id, chapter_id, book_id),
        ).fetchone()
        if version is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Version not found for this chapter",
            )
        db.execute(
            """
            UPDATE book_chapters
            SET translated_text = ?, translation_status = 'completed',
                text_version = text_version + 1,
                last_error = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND book_id = ?
            """,
            (version["translated_text"], chapter_id, book_id),
        )
        record_version(
            db,
            chapter_id=chapter_id,
            book_id=book_id,
            translated_text=version["translated_text"],
            source="restore",
            model_id=version["model_id"],
            prompt_version=version["prompt_version"],
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    updated = db.execute(
        "SELECT * FROM book_chapters WHERE id = ? AND book_id = ?",
        (chapter_id, book_id),
    ).fetchone()
    return dict(updated)


def _safe_filename_component(value: str) -> str:
    component = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", value).strip(" .-")[:100]
    if not component:
        return "book"
    device_name = component.split(".", 1)[0].upper()
    if device_name in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(
        r"(?:COM|LPT)[1-9]",
        device_name,
    ):
        return f"book-{component}"
    return component


@router.get("/{book_id}/export")
def export_book_translation(
    book_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    chapter_id: int | None = Query(default=None),
    file_format: Literal["txt", "md"] = Query(default="txt", alias="format"),
):
    book = db.execute(
        "SELECT title FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")

    if chapter_id is None:
        rows = db.execute(
            """
            SELECT chapter_number, title, translated_text
            FROM book_chapters
            WHERE book_id = ? AND translation_status = 'completed'
                AND translated_text IS NOT NULL
            ORDER BY chapter_number
            """,
            (book_id,),
        ).fetchall()
    else:
        row = db.execute(
            """
            SELECT chapter_number, title, translated_text, translation_status
            FROM book_chapters
            WHERE id = ? AND book_id = ?
            """,
            (chapter_id, book_id),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found in this book",
            )
        if row["translation_status"] != "completed" or row["translated_text"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This chapter does not have a completed translation to export.",
            )
        rows = [row]

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This book has no completed translations to export.",
        )

    sections = []
    for row in rows:
        heading = f"Chapter {row['chapter_number']}: {row['title']}"
        if file_format == "md":
            sections.append(f"## {heading}\n\n{row['translated_text']}")
        else:
            sections.append(f"{heading}\n{'-' * len(heading)}\n\n{row['translated_text']}")

    if file_format == "md":
        content = f"# {book['title']}\n\n" + "\n\n".join(sections)
    else:
        title = book["title"]
        content = f"{title}\n{'=' * len(title)}\n\n" + "\n\n".join(sections)

    filename = _safe_filename_component(book["title"])
    if chapter_id is not None:
        filename += f"-chapter-{rows[0]['chapter_number']}"
    download_name = f"{filename}.{file_format}"
    fallback_name = f"noveltrans-book-{book_id}"
    if chapter_id is not None:
        fallback_name += f"-chapter-{rows[0]['chapter_number']}"
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{fallback_name}.{file_format}"; '
            f"filename*=UTF-8''{quote(download_name, safe='')}"
        )
    }
    return Response(content, media_type="text/plain", headers=headers)


@router.post(
    "/{book_id}/chapters/{chapter_id}/translate",
    response_model=BookChapterResponse,
)
def translate_book_chapter(
    book_id: int,
    chapter_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    service: Annotated[TranslationService, Depends(get_translation_service)],
):
    row = db.execute(
        """
        SELECT c.*, b.context_notes AS book_context_notes, b.genre
        FROM book_chapters AS c
        JOIN books AS b ON b.id = c.book_id
        WHERE c.id = ? AND c.book_id = ?
        """,
        (chapter_id, book_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found in this book",
        )
    service = service.for_genre(row["genre"])

    try:
        service.validate_context(
            book_id=book_id,
            chapter_number=row["chapter_number"],
            book_notes=row["book_context_notes"],
            manual_notes=row["context_notes"],
        )
    except ContextLimitExceeded as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    start_revision = row["revision"] + 1
    cursor = db.execute(
        """
        UPDATE book_chapters
        SET translation_status = 'pending', last_error = NULL,
            revision = revision + 1,
            prompt_eval_count = NULL, prompt_eval_duration = NULL,
            eval_count = NULL, eval_duration = NULL, total_duration = NULL,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND revision = ?
        """,
        (chapter_id, row["revision"]),
    )
    if cursor.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This chapter changed before translation could start.",
        )
    db.commit()

    try:
        result = service.translate(
            book_id=book_id,
            chapter_number=row["chapter_number"],
            source_text=row["source_text"],
            manual_notes=row["context_notes"],
            book_notes=row["book_context_notes"],
        )
    except ContextLimitExceeded as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except LocalModelUnavailable as error:
        _mark_translation_failed(db, chapter_id, str(error), start_revision)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except TranslationProviderError as error:
        _mark_translation_failed(db, chapter_id, str(error), start_revision)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    cursor = db.execute(
        """
        UPDATE book_chapters
        SET translated_text = ?, translation_status = 'completed',
            text_version = text_version + 1,
            model_id = ?, prompt_version = ?, translated_at = CURRENT_TIMESTAMP,
            last_error = NULL, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND revision = ? AND translation_status = 'pending'
        """,
        (
            result.translated_text,
            result.model_id,
            result.prompt_version,
            chapter_id,
            start_revision,
        ),
    )
    if cursor.rowcount > 0:
        record_version(
            db,
            chapter_id=chapter_id,
            book_id=book_id,
            translated_text=result.translated_text,
            source="ai",
            model_id=result.model_id,
            prompt_version=result.prompt_version,
        )
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A manual translation edit was saved while this AI translation was running.",
        )
    translated_row = db.execute(
        "SELECT * FROM book_chapters WHERE id = ?",
        (chapter_id,),
    ).fetchone()
    return dict(translated_row)


@router.post("/{book_id}/chapters/{chapter_id}/translate/stream")
def stream_book_chapter_translation(
    book_id: int,
    chapter_id: int,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    service: Annotated[TranslationService, Depends(get_translation_service)],
):
    row = db.execute(
        """
        SELECT c.*, b.context_notes AS book_context_notes, b.genre
        FROM book_chapters AS c
        JOIN books AS b ON b.id = c.book_id
        WHERE c.id = ? AND c.book_id = ?
        """,
        (chapter_id, book_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chapter not found in this book",
        )
    service = service.for_genre(row["genre"])

    try:
        service.validate_context(
            book_id=book_id,
            chapter_number=row["chapter_number"],
            book_notes=row["book_context_notes"],
            manual_notes=row["context_notes"],
        )
    except ContextLimitExceeded as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    start_revision = row["revision"] + 1
    cursor = db.execute(
        """
        UPDATE book_chapters
        SET translation_status = 'pending', last_error = NULL,
            revision = revision + 1,
            prompt_eval_count = NULL, prompt_eval_duration = NULL,
            eval_count = NULL, eval_duration = NULL, total_duration = NULL,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND revision = ?
        """,
        (chapter_id, row["revision"]),
    )
    if cursor.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This chapter changed before translation could start.",
        )
    db.commit()

    async def event_stream():
        iterator = None
        worker_task = None
        translated_parts = []
        metrics = None
        saw_done = False
        try:
            iterator = iter(
                service.translate_stream(
                    book_id=book_id,
                    chapter_number=row["chapter_number"],
                    source_text=row["source_text"],
                    manual_notes=row["context_notes"],
                    book_notes=row["book_context_notes"],
                )
            )
            while True:
                worker_task = asyncio.create_task(
                    asyncio.to_thread(_pull_next, iterator)
                )
                try:
                    has_chunk, chunk = await asyncio.shield(worker_task)
                except asyncio.CancelledError:
                    service.cancel_active_stream()
                    await asyncio.shield(
                        asyncio.gather(worker_task, return_exceptions=True)
                    )
                    worker_task = None
                    raise
                worker_task = None
                if not has_chunk:
                    break
                if chunk.text:
                    translated_parts.append(chunk.text)
                    yield _sse_event("delta", {"text": chunk.text})
                if chunk.done:
                    saw_done = True
                    metrics = chunk.metrics

            translated_text = _sanitize_translation_output(
                row["source_text"],
                "".join(translated_parts),
            )
            if not saw_done or not translated_text.strip():
                raise TranslationProviderError(
                    "The translation stream ended before a complete translation was produced."
                )

            metric_values = asdict(metrics) if metrics is not None else {}
            cursor = db.execute(
                """
                UPDATE book_chapters
                SET translated_text = ?, translation_status = 'completed',
                    text_version = text_version + 1,
                    model_id = ?, prompt_version = ?, translated_at = CURRENT_TIMESTAMP,
                    prompt_eval_count = ?, prompt_eval_duration = ?, eval_count = ?,
                    eval_duration = ?, total_duration = ?, last_error = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND revision = ? AND translation_status = 'pending'
                """,
                (
                    translated_text,
                    service.provider.model_id,
                    PROMPT_VERSION,
                    metric_values.get("prompt_eval_count"),
                    metric_values.get("prompt_eval_duration"),
                    metric_values.get("eval_count"),
                    metric_values.get("eval_duration"),
                    metric_values.get("total_duration"),
                    chapter_id,
                    start_revision,
                ),
            )
            if cursor.rowcount > 0:
                record_version(
                    db,
                    chapter_id=chapter_id,
                    book_id=book_id,
                    translated_text=translated_text,
                    source="ai",
                    model_id=service.provider.model_id,
                    prompt_version=PROMPT_VERSION,
                )
            db.commit()
            if cursor.rowcount == 0:
                yield _sse_event(
                    "error",
                    {
                        "message": "A manual translation edit was saved while this AI translation was running.",
                        "status": 409,
                    },
                )
                return
            completed_row = db.execute(
                "SELECT * FROM book_chapters WHERE id = ?",
                (chapter_id,),
            ).fetchone()
            yield _sse_event(
                "completed",
                {
                    "chapter": dict(completed_row),
                    "metrics": {
                        **metric_values,
                        "tokens_per_second": (
                            metrics.tokens_per_second if metrics is not None else None
                        ),
                    },
                },
            )
        except asyncio.CancelledError:
            raise
        except ContextLimitExceeded as error:
            yield _sse_event(
                "error",
                {"message": str(error), "status": 422},
            )
        except LocalModelUnavailable as error:
            _mark_translation_failed(db, chapter_id, str(error), start_revision)
            yield _sse_event("error", {"message": str(error), "status": 503})
        except TranslationProviderError as error:
            _mark_translation_failed(db, chapter_id, str(error), start_revision)
            yield _sse_event("error", {"message": str(error), "status": 502})
        finally:
            service.cancel_active_stream()
            if worker_task is not None and not worker_task.done():
                await asyncio.shield(
                    asyncio.gather(worker_task, return_exceptions=True)
                )
            close = getattr(iterator, "close", None)
            if close is not None:
                try:
                    close()
                except ValueError:
                    pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


def _mark_translation_failed(
    db: sqlite3.Connection,
    chapter_id: int,
    error_message: str,
    revision: int | None = None,
) -> None:
    where_clause = "WHERE id = ?"
    parameters: tuple = (error_message, chapter_id)
    if revision is not None:
        where_clause = "WHERE id = ? AND revision = ?"
        parameters = (error_message, chapter_id, revision)
    db.execute(
        f"""
        UPDATE book_chapters
        SET translation_status = 'failed', last_error = ?,
            prompt_eval_count = NULL, prompt_eval_duration = NULL,
            eval_count = NULL, eval_duration = NULL, total_duration = NULL,
            updated_at = CURRENT_TIMESTAMP
        {where_clause}
        """,
        parameters,
    )
    db.commit()


def _pull_next(iterator):
    try:
        return True, next(iterator)
    except StopIteration:
        return False, None


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
