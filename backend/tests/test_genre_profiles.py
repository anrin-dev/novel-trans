import sqlite3
from unittest.mock import patch

from app.api.books import create_book
from app.core.config import configured_model_id, create_translation_provider
from app.db.database import init_db
from app.schemas.books import BookCreate
from app.services.translation import (
    GENRE_STYLE_PRESETS,
    SYSTEM_PROMPT,
    TranslationService,
)
from app.services.translation_provider import (
    OpenAICompatibleConfig,
    OpenAICompatibleTranslationProvider,
)


def test_legacy_database_migration_adds_general_genre_without_losing_book(tmp_path):
    connection = sqlite3.connect(str(tmp_path / "legacy.sqlite3"))
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute("INSERT INTO books (title) VALUES ('Existing book')")
    connection.commit()

    init_db(connection)

    book = connection.execute("SELECT title, genre FROM books WHERE id = 1").fetchone()
    connection.close()

    assert dict(book) == {"title": "Existing book", "genre": "general"}


def test_book_create_without_genre_remains_general(test_db):
    created = create_book(
        BookCreate.model_validate({"title": "Legacy request"}),
        test_db,
    )

    assert created["genre"] == "general"


def test_ollama_genre_model_uses_optional_tag_and_falls_back(monkeypatch):
    monkeypatch.setenv("INFERENCE_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "noveltrans-ft:q4_k_m")
    monkeypatch.setenv("OLLAMA_MODEL_XIANXIA", "noveltrans-xianxia:q4_k_m")
    monkeypatch.setenv("OLLAMA_MODEL_FANTASY_SCIFI", " ")

    assert configured_model_id("xianxia") == "noveltrans-xianxia:q4_k_m"
    assert configured_model_id("modern") == "noveltrans-ft:q4_k_m"
    assert configured_model_id("fantasy_scifi") == "noveltrans-ft:q4_k_m"
    assert create_translation_provider("modern").model_id == "noveltrans-ft:q4_k_m"


def test_openai_compat_translation_appends_safe_genre_style_line():
    provider = OpenAICompatibleTranslationProvider(
        OpenAICompatibleConfig(
            base_url="https://api.example.test/v1",
            api_key="test-key",
            model="test-model",
        )
    )
    service = TranslationService(provider=provider).for_genre("xianxia")

    with patch.object(provider, "translate", return_value="Xin chào.") as translate:
        service.translate(book_id=1, chapter_number=1, source_text="Hello.")

    system_prompt, _ = translate.call_args.args
    assert system_prompt == f"{SYSTEM_PROMPT}\n\n{GENRE_STYLE_PRESETS['xianxia']}"
