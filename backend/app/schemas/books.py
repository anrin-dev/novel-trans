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
    genre: BookGenre = "general"

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value


class BookContextUpdate(BaseModel):
    context_notes: str = Field(default="", max_length=20_000)


class BookContextResponse(BaseModel):
    id: int
    context_notes: str


class BookResponse(BaseModel):
    id: int
    title: str
    genre: BookGenre = "general"
    created_at: str
    chapter_count: int = 0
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


class BookChapterTranslationUpdate(BaseModel):
    translated_text: str = Field(..., min_length=1)

    @field_validator("translated_text")
    @classmethod
    def translation_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("translated_text must not be blank")
        return value


class BookChapterResponse(BaseModel):
    id: int
    book_id: int
    chapter_number: int
    title: str
    source_text: str
    context_notes: str
    translated_text: str | None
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

