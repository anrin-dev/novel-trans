from typing import Protocol


BOOK_CONTEXT_LIMIT = 20_000
CHAPTER_CONTEXT_LIMIT = 20_000
COMPOSED_CONTEXT_LIMIT = BOOK_CONTEXT_LIMIT + CHAPTER_CONTEXT_LIMIT


class ContextLimitExceeded(ValueError):
    def __init__(self, scope: str, size: int, limit: int) -> None:
        self.scope = scope
        self.size = size
        self.limit = limit
        super().__init__(
            f"{scope} context exceeds the {limit:,}-character limit "
            f"(received {size:,}). Shorten it and retry."
        )


class ComposedContext:
    def __init__(self, book_notes: str = "", chapter_notes: str = "") -> None:
        self.book_notes = book_notes.strip()
        self.chapter_notes = chapter_notes.strip()

        if len(self.book_notes) > BOOK_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Book",
                len(self.book_notes),
                BOOK_CONTEXT_LIMIT,
            )
        if len(self.chapter_notes) > CHAPTER_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Chapter",
                len(self.chapter_notes),
                CHAPTER_CONTEXT_LIMIT,
            )
        composed_size = len(self.book_notes) + len(self.chapter_notes)
        if composed_size > COMPOSED_CONTEXT_LIMIT:
            raise ContextLimitExceeded(
                "Combined",
                composed_size,
                COMPOSED_CONTEXT_LIMIT,
            )


class ContextProvider(Protocol):
    def get_context(
        self,
        book_id: int,
        chapter_number: int,
        book_notes: str,
        chapter_notes: str,
    ) -> ComposedContext:
        """Return translation context for a chapter without mutating its source."""


class ManualNotesContextProvider:
    """Provide user-authored notes now; a confirmed-KB adapter can replace this later."""

    def get_context(
        self,
        book_id: int,
        chapter_number: int,
        book_notes: str,
        chapter_notes: str,
    ) -> ComposedContext:
        return ComposedContext(book_notes=book_notes, chapter_notes=chapter_notes)
