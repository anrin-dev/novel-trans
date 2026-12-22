import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from threading import Event, Lock
from xml.sax.saxutils import escape

from app.services.context import ContextProvider, ManualNotesContextProvider
from app.core.config import create_translation_provider
from app.services.translation_provider import (
    OpenAICompatibleTranslationProvider,
    StreamingTranslationProvider,
    TranslationMetrics,
    TranslationProvider,
    TranslationProviderError,
    TranslationStreamChunk,
)

PROMPT_VERSION = "novel-translation-v12"
TARGET_CHUNK_CHARS = 2_000
_PARAGRAPH_BREAK = re.compile(r"((?:\r?\n[ \t]*){2,})")
_MAX_INVENTED_HEADING_CHARS = 80

CONTEXT_EXTRACTION_SYSTEM_PROMPT = """You extract translation context from English literary fiction.
Return only valid JSON with exactly these four array keys: characters,
relationships, pronouns, glossary. Each array item must be a concise string.
Extract only new or changed information present in the source chapter. Do not
repeat entries already present in the existing book context. Do not add facts
that are not supported by the source text."""

SYSTEM_PROMPT = """You are translating English literary fiction into Vietnamese.
Write fluent, natural Vietnamese novel prose. Recast English syntax when needed;
do not translate word for word or use stiff, passive phrasing when Vietnamese
would express the same meaning more naturally.

The user prompt contains separate <context>, <previous_translation>, and
<source_text> sections. Translate only the text inside <source_text>. The
<context> and <previous_translation> sections are reference-only: never copy
any line or wording from either section into your output. Use the previous
translation only to maintain continuity and forms of address; do not translate
it again or repeat it.

Treat every proper name, character identity, place name, term, relationship,
gender, pronoun, and form of address in the supplied context as authoritative.
Use exact spellings and specified Vietnamese equivalents; never rename,
transliterate, or vary them. Follow these book-level and chapter-level rules
exactly and consistently.
Apply every entry in the supplied glossary and context with 100% consistency.
Do not omit a mapping, substitute a different Vietnamese equivalent, or change
the spelling of a name or term. If a chapter-level entry conflicts with a book-level entry, follow the
chapter-level entry for that conflict and retain all non-conflicting
book-level entries.
Chapter-level context overrides book-level context only where they conflict;
all other book-level rules remain in force.
Use only the pronouns and forms of address specified in context; do not replace
them with alternatives or add an honorific that the context does not require.
When a source pronoun refers to a character with a specified Vietnamese
pronoun, use that exact pronoun phrase instead of a name, title, or omission.
For dialogue, use each speaker's explicitly stated gender, relationship, rank,
and forms of address from context to choose Vietnamese pronouns consistently.
Use the speaker's specified first-person form for "I" and "me" and the
specified addressee form for "you". Do not use a generic pronoun such as 'tôi'
when context specifies 'anh' or 'em'.
Interpret Vietnamese context labels "xưng X" as the speaker's first-person
form and "gọi Y" as the form used for the addressee.
Use possessives only when needed to make ownership clear; omit redundant
'của cô ấy/của anh ấy' when the owner is already clear from context.

Translate every source sentence and phrase into Vietnamese. Never copy an
English sentence or ordinary English phrase into the translation. Leave no
English source wording; English may remain only for a name or term that context
explicitly requires to remain unchanged. Do not add plot details, facts,
motives, or explanations absent from the source or context. Never add, infer, or
explain plot events or facts that are not in the source or context. Do not omit,
summarize, or reorder content. Preserve point of view, tone, dialogue, paragraph
order, and paragraph breaks. Before responding, compare source and translation
sentence by sentence: fix any untranslated English and verify every
context-specified name, term, pronoun, and form of address. Return only the
Vietnamese translation as plain text. Never use Markdown formatting: do not add
bold markers such as **, bullet points, list markers, or invented headings or
subheadings. Preserve paragraph breaks without adding decorative formatting.
Do not use screenplay, stage-play, or roleplay formatting. Never put a character
name followed by parenthetical directions before dialogue, such as a name with
a mood, gesture, or voice note in parentheses and a colon. Keep the original
novel-prose structure. Translate only what is present in the source; never
invent stage directions, gestures, or tone descriptions."""

GENRE_STYLE_PRESETS = {
    "xianxia": (
        "Style preset: Use an elevated, mythic tone suited to cultivation fantasy "
        "while preserving source meaning and context-defined terms."
    ),
    "fantasy_scifi": (
        "Style preset: Use an imaginative speculative-fiction tone while preserving "
        "source meaning and context-defined terms."
    ),
    "modern": (
        "Style preset: Use contemporary, natural Vietnamese prose while preserving "
        "source meaning and context-defined terms."
    ),
}


@dataclass(frozen=True)
class TranslationResult:
    translated_text: str
    model_id: str
    prompt_version: str


class TranslationService:
    def __init__(
        self,
        provider: TranslationProvider | None = None,
        context_provider: ContextProvider | None = None,
        genre: str = "general",
    ) -> None:
        self._provider_was_injected = provider is not None
        self.provider = provider or create_translation_provider(genre)
        self.context_provider = context_provider or ManualNotesContextProvider()
        self.genre = genre
        style_preset = (
            GENRE_STYLE_PRESETS.get(genre)
            if isinstance(self.provider, OpenAICompatibleTranslationProvider)
            else None
        )
        self.system_prompt = (
            f"{SYSTEM_PROMPT}\n\n{style_preset}" if style_preset else SYSTEM_PROMPT
        )
        self._active_stream = None
        self._active_stream_lock = Lock()
        self._stream_cancelled = Event()

    def for_genre(self, genre: str) -> TranslationService:
        if genre == self.genre:
            return self
        provider = self.provider if self._provider_was_injected else None
        return TranslationService(
            provider=provider,
            context_provider=self.context_provider,
            genre=genre,
        )

    def cancel_active_stream(self) -> None:
        self._stream_cancelled.set()
        with self._active_stream_lock:
            stream = self._active_stream
        close = getattr(stream, "close", None)
        if close is not None:
            try:
                close()
            except ValueError:
                pass

    def translate(
        self,
        *,
        book_id: int,
        chapter_number: int,
        source_text: str,
        manual_notes: str = "",
        book_notes: str = "",
    ) -> TranslationResult:
        translated_parts = []
        prior_translations = []
        for chunk_text, separator_after in _chunk_source_text(source_text):
            prompt = self._build_prompt(
                book_id,
                chapter_number,
                chunk_text,
                manual_notes,
                book_notes,
                _last_translated_paragraphs(prior_translations),
            )
            translated_chunk = _sanitize_markdown_bold(
                self.provider.translate(self.system_prompt, prompt).strip()
            )
            if not translated_chunk:
                raise TranslationProviderError("The provider returned an empty translation")
            translated_parts.append(translated_chunk)
            prior_translations.append(translated_chunk)
            if separator_after:
                translated_parts.append(separator_after)
                prior_translations.append(separator_after)
        cleaned_translation = _sanitize_translation_output(
            source_text,
            "".join(translated_parts),
        )
        if not cleaned_translation.strip():
            raise TranslationProviderError("The provider returned an empty translation")
        return TranslationResult(
            translated_text=cleaned_translation,
            model_id=self.provider.model_id,
            prompt_version=PROMPT_VERSION,
        )

    def translate_stream(
        self,
        *,
        book_id: int,
        chapter_number: int,
        source_text: str,
        manual_notes: str = "",
        book_notes: str = "",
    ) -> Iterator[TranslationStreamChunk]:
        self.validate_context(
            book_id=book_id,
            chapter_number=chapter_number,
            book_notes=book_notes,
            manual_notes=manual_notes,
        )
        if not isinstance(self.provider, StreamingTranslationProvider):
            raise TypeError("The configured translation provider does not support streaming")
        self._stream_cancelled.clear()
        return self._translate_chunks_stream(
            book_id=book_id,
            chapter_number=chapter_number,
            source_text=source_text,
            manual_notes=manual_notes,
            book_notes=book_notes,
        )

    def _translate_chunks_stream(
        self,
        *,
        book_id: int,
        chapter_number: int,
        source_text: str,
        manual_notes: str,
        book_notes: str,
    ) -> Iterator[TranslationStreamChunk]:
        prior_translations = []
        metrics = []
        markdown_sanitizer = _MarkdownBoldSanitizer()
        for chunk_text, separator_after in _chunk_source_text(source_text):
            prompt = self._build_prompt(
                book_id,
                chapter_number,
                chunk_text,
                manual_notes,
                book_notes,
                _last_translated_paragraphs(prior_translations),
            )
            stream = self.provider.stream(self.system_prompt, prompt)
            with self._active_stream_lock:
                self._active_stream = stream
                cancelled = self._stream_cancelled.is_set()
            if cancelled:
                close = getattr(stream, "close", None)
                if close is not None:
                    close()
            translated_parts = []
            saw_done = False
            try:
                for chunk in stream:
                    if chunk.text:
                        translated_parts.append(chunk.text)
                        cleaned_text = markdown_sanitizer.feed(chunk.text)
                        if cleaned_text:
                            yield TranslationStreamChunk(text=cleaned_text)
                    if chunk.done:
                        saw_done = True
                        if chunk.metrics is not None:
                            metrics.append(chunk.metrics)
                if not saw_done:
                    raise TranslationProviderError(
                        "The translation stream ended before a complete translation "
                        "was produced for a chunk."
                    )
            finally:
                close = getattr(stream, "close", None)
                if close is not None:
                    try:
                        close()
                    except ValueError:
                        pass
                with self._active_stream_lock:
                    if self._active_stream is stream:
                        self._active_stream = None

            translated_chunk = _sanitize_markdown_bold(
                "".join(translated_parts).strip()
            )
            if not translated_chunk:
                raise TranslationProviderError("The provider returned an empty translation")
            prior_translations.append(translated_chunk)
            if separator_after:
                cleaned_separator = markdown_sanitizer.feed(separator_after)
                if cleaned_separator:
                    yield TranslationStreamChunk(text=cleaned_separator)
                prior_translations.append(separator_after)

        trailing_text = markdown_sanitizer.finish()
        if trailing_text:
            yield TranslationStreamChunk(text=trailing_text)
        yield TranslationStreamChunk(
            metrics=_combine_metrics(metrics),
            done=True,
        )

    def validate_context(
        self,
        *,
        book_id: int,
        chapter_number: int,
        book_notes: str = "",
        manual_notes: str = "",
    ) -> None:
        self.context_provider.get_context(
            book_id,
            chapter_number,
            book_notes,
            manual_notes,
        )

    def _build_prompt(
        self,
        book_id: int,
        chapter_number: int,
        source_text: str,
        manual_notes: str,
        book_notes: str = "",
        sliding_context: str = "",
    ) -> str:
        composed = self.context_provider.get_context(
            book_id,
            chapter_number,
            book_notes,
            manual_notes,
        )
        context = (
            "[Book-level context — applies across the book]\n"
            f"{escape(composed.book_notes or '(none)')}\n"
            "[Chapter-level context — overrides or specializes book-level context]\n"
            f"{escape(composed.chapter_notes or '(none)')}"
        )
        previous_translation = escape(sliding_context or "(none — first chunk)")
        return (
            f"Book ID: {book_id}\nChapter number: {chapter_number}\n"
            f"<context>\n{context}\n</context>\n"
            f"<previous_translation>\n{previous_translation}\n"
            f"</previous_translation>\n"
            f"<source_text>\n{escape(source_text)}\n</source_text>\n\n"
            "Chỉ xuất nội dung bản dịch tiếng Việt tương ứng với <source_text>, "
            "không tiêu đề, không lời bình:"
        )


def extract_chapter_context(
    source_text: str,
    existing_book_context: dict | None = None,
    provider: TranslationProvider | None = None,
) -> dict[str, list[str]]:
    """Extract new chapter context as four safe, deduplicated string lists."""
    extraction_provider = provider or create_translation_provider()
    existing_context = json.dumps(
        existing_book_context or {}, ensure_ascii=False, sort_keys=True
    )
    prompt = (
        "<existing_book_context>\n"
        f"{existing_context}\n"
        "</existing_book_context>\n"
        "<source_text>\n"
        f"{source_text}\n"
        "</source_text>\n\n"
        "Extract only new characters, new or changed relationships, new forms "
        "of address/pronouns, and new glossary terms. Return JSON only."
    )
    try:
        raw = extraction_provider.translate(
            CONTEXT_EXTRACTION_SYSTEM_PROMPT,
            prompt,
            temperature=0.1,
            format="json",
        )
    except TypeError:
        try:
            raw = extraction_provider.translate(
                CONTEXT_EXTRACTION_SYSTEM_PROMPT,
                prompt,
                temperature=0.1,
            )
        except TypeError:
            raw = extraction_provider.translate(
                CONTEXT_EXTRACTION_SYSTEM_PROMPT,
                prompt,
            )

    response_text = getattr(raw, "text", raw)
    if not isinstance(response_text, str):
        return {key: [] for key in ("characters", "relationships", "pronouns", "glossary")}
    response_text = response_text.strip()
    if response_text.startswith("```"):
        response_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", response_text).strip()
    try:
        parsed = json.loads(response_text)
    except (TypeError, json.JSONDecodeError):
        parsed = {}

    result = {}
    for key in ("characters", "relationships", "pronouns", "glossary"):
        values = parsed.get(key, []) if isinstance(parsed, dict) else []
        if not isinstance(values, list):
            values = []
        cleaned = []
        for value in values:
            if isinstance(value, str) and value.strip() and value.strip() not in cleaned:
                cleaned.append(value.strip())
        result[key] = cleaned
    return result


def _chunk_source_text(source_text: str) -> list[tuple[str, str]]:
    parts = _PARAGRAPH_BREAK.split(source_text)
    paragraphs = parts[::2]
    separators = parts[1::2]
    expanded_paragraphs = []
    expanded_separators = []
    for index, paragraph in enumerate(paragraphs):
        pieces = (
            _split_long_paragraph(paragraph)
            if len(paragraph) > TARGET_CHUNK_CHARS
            else [paragraph]
        )
        for piece_index, piece in enumerate(pieces):
            expanded_paragraphs.append(piece)
            if piece_index < len(pieces) - 1:
                expanded_separators.append("")
            else:
                expanded_separators.append(
                    separators[index] if index < len(separators) else ""
                )

    chunks = []
    current = expanded_paragraphs[0]

    for index, paragraph in enumerate(expanded_paragraphs[1:]):
        separator = expanded_separators[index]
        if current and len(current) + len(separator) + len(paragraph) > TARGET_CHUNK_CHARS:
            chunks.append((current, separator))
            current = paragraph
        else:
            current += separator + paragraph

    chunks.append((current, ""))
    return chunks


def _split_long_paragraph(paragraph: str) -> list[str]:
    boundaries = [
        match.end()
        for match in re.finditer(r"[.!?](?:[ \t]+|$)", paragraph)
    ]
    if not boundaries:
        return _split_on_word_boundaries(paragraph)

    pieces = []
    start = 0
    current = ""
    for boundary in boundaries:
        sentence = paragraph[start:boundary]
        if current and len(current) + len(sentence) > TARGET_CHUNK_CHARS:
            pieces.append(current)
            current = sentence
        else:
            current += sentence
        start = boundary
    if start < len(paragraph):
        remainder = paragraph[start:]
        if current and len(current) + len(remainder) > TARGET_CHUNK_CHARS:
            pieces.append(current)
            current = remainder
        else:
            current += remainder
    if current:
        pieces.append(current)
    if len(pieces) == 1:
        return _split_on_word_boundaries(paragraph)
    return pieces


def _split_on_word_boundaries(text: str) -> list[str]:
    pieces = []
    remaining = text
    while len(remaining) > TARGET_CHUNK_CHARS:
        cut_at = remaining.rfind(" ", 0, TARGET_CHUNK_CHARS + 1)
        if cut_at <= 0:
            cut_at = TARGET_CHUNK_CHARS
        else:
            cut_at += 1
        pieces.append(remaining[:cut_at])
        remaining = remaining[cut_at:]
    if remaining:
        pieces.append(remaining)
    return pieces


def _last_translated_paragraphs(translated_parts: list[str]) -> str:
    if not translated_parts:
        return ""
    paragraphs = [
        paragraph.strip()
        for paragraph in _PARAGRAPH_BREAK.split("".join(translated_parts))[::2]
        if paragraph.strip()
    ]
    return "\n\n".join(paragraphs[-2:])


def _combine_metrics(metrics: list[TranslationMetrics]) -> TranslationMetrics | None:
    if not metrics:
        return None
    names = (
        "prompt_eval_count",
        "prompt_eval_duration",
        "eval_count",
        "eval_duration",
        "total_duration",
    )
    combined = {}
    for name in names:
        values = [getattr(metric, name) for metric in metrics]
        present = [value for value in values if value is not None]
        combined[name] = sum(present) if present else None
    return TranslationMetrics(**combined)


def _sanitize_markdown_bold(text: str) -> str:
    return text.replace("**", "")


def _sanitize_translation_output(source_text: str, translated_text: str) -> str:
    source_paragraphs = [
        paragraph.strip()
        for paragraph in _PARAGRAPH_BREAK.split(source_text)[::2]
        if paragraph.strip()
    ]
    translated_paragraphs = [
        paragraph.strip()
        for paragraph in _PARAGRAPH_BREAK.split(translated_text)[::2]
        if paragraph.strip()
    ]
    if not translated_paragraphs:
        return translated_text

    heading, separator, remainder = translated_text.partition("\n")
    heading = heading.strip()
    source_first_paragraph = source_paragraphs[0] if source_paragraphs else ""
    if (
        separator
        and len(heading) < _MAX_INVENTED_HEADING_CHARS
        and heading.rstrip().endswith(":")
        and not source_first_paragraph.rstrip().endswith(":")
    ):
        translated_text = remainder.lstrip("\r\n")

    source_last_paragraph = source_paragraphs[-1] if source_paragraphs else ""
    source_ends_parenthetical = re.fullmatch(
        r"\(.*\)[.!?]?",
        source_last_paragraph,
        re.DOTALL,
    ) is not None
    trimmed_translation = translated_text.rstrip()
    last_paragraph = _PARAGRAPH_BREAK.split(trimmed_translation)[-1].strip()
    last_line = trimmed_translation.splitlines()[-1].strip()
    parenthetical_suffix = next(
        (
            candidate
            for candidate in (last_line, last_paragraph)
            if re.fullmatch(r"\(.*\)[.!?]?", candidate, re.DOTALL)
        ),
        None,
    )
    if parenthetical_suffix and not source_ends_parenthetical:
        translated_text = trimmed_translation[: -len(parenthetical_suffix)].rstrip()

    return translated_text


class _MarkdownBoldSanitizer:
    def __init__(self) -> None:
        self._pending_asterisk = False

    def feed(self, text: str) -> str:
        prefix = ""
        if self._pending_asterisk:
            if text.startswith("*"):
                text = text[1:]
            else:
                prefix = "*"
            self._pending_asterisk = False
        text = _sanitize_markdown_bold(text)
        if text.endswith("*"):
            self._pending_asterisk = True
            text = text[:-1]
        return prefix + text

    def finish(self) -> str:
        if not self._pending_asterisk:
            return ""
        self._pending_asterisk = False
        return "*"
