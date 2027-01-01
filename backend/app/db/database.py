import os
import sqlite3
from collections.abc import Generator
from pathlib import Path

from app.config import PROJECT_ROOT, load_environment

load_environment()

BASE_DIR = PROJECT_ROOT / "backend"
DEFAULT_DB_PATH = BASE_DIR.parent / "data" / "database" / "chapters.sqlite3"
DATABASE_PATH = os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH))


def get_db_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    if db_path is not None:
        path = Path(db_path)
    else:
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            sqlite_prefix = "sqlite:///"
            if not database_url.startswith(sqlite_prefix):
                raise ValueError("DATABASE_URL must use the sqlite:/// scheme")
            path = Path(database_url[len(sqlite_prefix):])
        else:
            path = Path(DATABASE_PATH)
    if path != Path(":memory:"):
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL DEFAULT '',
                context_notes TEXT NOT NULL DEFAULT '',
                genre TEXT NOT NULL DEFAULT 'general',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        book_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(books)").fetchall()
        }
        if "author" not in book_columns:
            conn.execute(
                "ALTER TABLE books ADD COLUMN author TEXT NOT NULL DEFAULT ''"
            )
        if "context_notes" not in book_columns:
            conn.execute(
                "ALTER TABLE books ADD COLUMN context_notes TEXT NOT NULL DEFAULT ''"
            )
        if "genre" not in book_columns:
            conn.execute(
                "ALTER TABLE books ADD COLUMN genre TEXT NOT NULL DEFAULT 'general'"
            )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS book_covers (
                book_id INTEGER PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
                mime TEXT NOT NULL,
                data BLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS book_chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_number INTEGER NOT NULL CHECK (chapter_number > 0),
                title TEXT NOT NULL,
                source_text TEXT NOT NULL,
                context_notes TEXT NOT NULL DEFAULT '',
                translated_text TEXT,
                revision INTEGER NOT NULL DEFAULT 0,
                text_version INTEGER NOT NULL DEFAULT 0,
                translation_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (translation_status IN ('pending', 'completed', 'failed')),
                model_id TEXT,
                prompt_version TEXT,
                prompt_eval_count INTEGER,
                prompt_eval_duration INTEGER,
                eval_count INTEGER,
                eval_duration INTEGER,
                total_duration INTEGER,
                translated_at TIMESTAMP,
                last_error TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (book_id, chapter_number)
            );
            """
        )
        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(book_chapters)").fetchall()
        }
        if "revision" not in columns:
            conn.execute(
                "ALTER TABLE book_chapters "
                "ADD COLUMN revision INTEGER NOT NULL DEFAULT 0"
            )
        conn.execute(
            "UPDATE book_chapters SET revision = 0 WHERE revision IS NULL"
        )
        if "text_version" not in columns:
            conn.execute(
                "ALTER TABLE book_chapters "
                "ADD COLUMN text_version INTEGER NOT NULL DEFAULT 0"
            )
        conn.execute(
            "UPDATE book_chapters SET text_version = 0 WHERE text_version IS NULL"
        )
        for column in (
            "prompt_eval_count",
            "prompt_eval_duration",
            "eval_count",
            "eval_duration",
            "total_duration",
        ):
            if column not in columns:
                conn.execute(f"ALTER TABLE book_chapters ADD COLUMN {column} INTEGER")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chapter_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chapter_id INTEGER NOT NULL REFERENCES book_chapters(id) ON DELETE CASCADE,
                book_id INTEGER NOT NULL,
                translated_text TEXT NOT NULL,
                source TEXT NOT NULL
                    CHECK (source IN ('ai', 'manual', 'autosave', 'restore', 'legacy')),
                model_id TEXT,
                prompt_version TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_chapter_versions_chapter_id
            ON chapter_versions (chapter_id, id DESC);
            """
        )
        conn.execute(
            """
            INSERT INTO chapter_versions
                (chapter_id, book_id, translated_text, source, model_id, prompt_version, created_at)
            SELECT
                c.id,
                c.book_id,
                c.translated_text,
                'legacy',
                c.model_id,
                c.prompt_version,
                COALESCE(c.translated_at, c.updated_at, CURRENT_TIMESTAMP)
            FROM book_chapters AS c
            WHERE c.translated_text IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM chapter_versions AS v WHERE v.chapter_id = c.id
              );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL DEFAULT '',
                avatar_mime TEXT,
                avatar BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL
            );
            """
        )


def renumber_book_chapters(
    conn: sqlite3.Connection,
    book_id: int,
    chapter_ids: list[int],
    *,
    insert_at: int | None = None,
) -> None:
    if not chapter_ids:
        return

    maximum = conn.execute(
        "SELECT COALESCE(MAX(chapter_number), 0) FROM book_chapters WHERE book_id = ?",
        (book_id,),
    ).fetchone()[0]
    offset = maximum + len(chapter_ids) + 1
    conn.execute(
        "UPDATE book_chapters SET chapter_number = chapter_number + ? WHERE book_id = ?",
        (offset, book_id),
    )

    for index, chapter_id in enumerate(chapter_ids, start=1):
        chapter_number = index
        if insert_at is not None and chapter_number >= insert_at:
            chapter_number += 1
        cursor = conn.execute(
            "UPDATE book_chapters SET chapter_number = ? WHERE id = ? AND book_id = ?",
            (chapter_number, chapter_id, book_id),
        )
        if cursor.rowcount != 1:
            raise RuntimeError(f"Chapter {chapter_id} disappeared during renumbering.")


def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()
