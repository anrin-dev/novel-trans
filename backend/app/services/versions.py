from __future__ import annotations

import sqlite3

MAX_VERSIONS_PER_CHAPTER = 50


def record_version(
    db: sqlite3.Connection,
    *,
    chapter_id: int,
    book_id: int,
    translated_text: str,
    source: str,
    model_id: str | None = None,
    prompt_version: str | None = None,
) -> int | None:
    """Record a translation snapshot inside the caller's transaction.

    - Skips inserting if the latest version has identical translated_text.
    - Coalesces consecutive 'autosave' writes within a 10-minute window.
    - Prunes history to the newest MAX_VERSIONS_PER_CHAPTER rows per chapter.
    Does NOT commit.
    """
    latest = db.execute(
        """
        SELECT id, translated_text, source,
               CASE
                   WHEN created_at >= datetime('now', '-10 minutes') THEN 1
                   ELSE 0
               END AS is_recent
        FROM chapter_versions
        WHERE chapter_id = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (chapter_id,),
    ).fetchone()

    if latest is not None and latest["translated_text"] == translated_text:
        return int(latest["id"])

    if (
        source == "autosave"
        and latest is not None
        and latest["source"] == "autosave"
        and latest["is_recent"] == 1
    ):
        db.execute(
            """
            UPDATE chapter_versions
            SET translated_text = ?, created_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (translated_text, latest["id"]),
        )
        return int(latest["id"])

    cursor = db.execute(
        """
        INSERT INTO chapter_versions
            (chapter_id, book_id, translated_text, source, model_id, prompt_version)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (chapter_id, book_id, translated_text, source, model_id, prompt_version),
    )
    new_id = int(cursor.lastrowid)

    db.execute(
        """
        DELETE FROM chapter_versions
        WHERE chapter_id = ?
          AND id NOT IN (
              SELECT id FROM chapter_versions
              WHERE chapter_id = ?
              ORDER BY id DESC
              LIMIT ?
          )
        """,
        (chapter_id, chapter_id, MAX_VERSIONS_PER_CHAPTER),
    )
    return new_id
