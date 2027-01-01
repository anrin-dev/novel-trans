from typing import Literal

from pydantic import BaseModel, Field, field_validator

BookGenre = Literal[
    "general",
    "xianxia",
    "fantasy_scifi",
    "modern",
    "classic_fantasy",
    "modern_scifi",
]


class BookCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    author: str = Field(default="", max_length=200)
    genre: BookGenre = "general"

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value


class BookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=200)
    genre: BookGenre | None = None

    @field_validator("title")
    @classmethod
    def optional_title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("title must not be blank")
        return value


class ImageDataUrlRequest(BaseModel):
    data_url: str = Field(..., min_length=1)


class BookContextUpdate(BaseModel):
    context_notes: str = Field(default="", max_length=20_000)


class BookContextResponse(BaseModel):
    id: int
    context_notes: str


class BookResponse(BaseModel):
    id: int
    title: str
    author: str = ""
    cover_url: str | None = None
    genre: BookGenre = "general"
    created_at: str
    chapter_count: int = 0
    completed_chapter_count: int = 0
    last_updated_at: str | None = None
    translation_status: str = "empty"


class BookChapterCreate(BaseModel):
    chapter_number: int = Field(..., ge=1)
    insert_at: int | None = Field(default=None, ge=1)
    title: str = Field(..., min_length=1, max_length=300)
    source_text: str = Field(..., min_length=1)
    context_notes: str = Field(default="", max_length=20_000)

    @field_validator("title", "source_text")
    @classmethod
    def required_text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("field must not be blank")
        return value


class BookChapterContextUpdate(BaseModel):
    context_notes: str = Field(default="", max_length=20_000)


class ContextExtractionRequest(BaseModel):
    source_text: str | None = None


class ContextExtractionResponse(BaseModel):
    characters: list[str]
    relationships: list[str]
    pronouns: list[str]
    glossary: list[str]
    extractor: str | None = None
    elapsed_ms: int | None = None


class BookChapterTranslationUpdate(BaseModel):
    translated_text: str = Field(..., min_length=1)
    autosave: bool = False
    expected_text_version: int | None = Field(default=None, ge=0)

    @field_validator("translated_text")
    @classmethod
    def translation_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("translated_text must not be blank")
        return value


class ChapterVersionRestoreRequest(BaseModel):
    expected_text_version: int | None = Field(default=None, ge=0)


class ChapterVersionSummary(BaseModel):
    id: int
    chapter_id: int
    source: str
    model_id: str | None = None
    prompt_version: str | None = None
    char_count: int
    preview: str
    created_at: str | None = None


class ChapterVersionDetail(ChapterVersionSummary):
    translated_text: str


class BookChapterResponse(BaseModel):
    id: int
    book_id: int
    chapter_number: int
    title: str
    source_text: str
    context_notes: str
    translated_text: str | None
    text_version: int = 0
    translation_status: str
    model_id: str | None
    prompt_version: str | None
    prompt_eval_count: int | None = None
    prompt_eval_duration: int | None = None
    eval_count: int | None = None
    eval_duration: int | None = None
    total_duration: int | None = None
    translated_at: str | None
    last_error: str | None
    created_at: str | None = None
    updated_at: str | None = None

