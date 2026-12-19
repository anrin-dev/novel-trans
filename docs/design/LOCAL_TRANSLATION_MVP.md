# Local-first translation workspace

## Scope

NovelTrans manages books, chapters, and chapter-by-chapter English-to-Vietnamese
literary translation. Book context and chapter context are entered and maintained
by the user: character notes, relationship notes, gender, pronouns and forms of
address, terminology, and other translation instructions. Book context applies
to all chapters in that book. Chapter context specializes or overrides book
context for one chapter. Automatic relationship extraction is out of scope and
is not implemented.

The original chapter text remains unchanged when context is edited, a
translation is generated, or its Vietnamese text is manually edited. The
application stores only a completed translation after Ollama signals successful
generation.

## Architecture

```text
React literary workspace (bilingual reader, manual editor, context inspector, export)
  -> FastAPI books/chapters API
    -> TranslationService (prompt + manual ContextProvider)
      -> TranslationProvider (Ollama)
        -> POST /api/chat at configured local Ollama endpoint
    -> SQLite books/book_chapters
    -> TXT/Markdown export response
```

For streaming, the route wraps the same `TranslationService` and provider in an
SSE response:

```text
Ollama JSONL records -> TranslationProvider stream
  -> TranslationService context/prompt
    -> FastAPI SSE: delta -> completed | error
      -> Fetch ReadableStream in React
```

The route does not persist deltas. Only after a terminal Ollama record confirms
successful completion does it save the complete translation, model/prompt
metadata, and available runtime statistics in one SQLite update. When a client
disconnects, the Ollama stream is closed; partial text remains an unsaved
preview. The original non-streaming translate endpoint remains available for
compatibility.

`TranslationService` owns prompt construction and business policy.
`TranslationProvider` owns model transport and streaming. `ContextProvider`
composes one bounded prompt from book-level and chapter-level manual notes.
The browser never connects directly to Ollama. The English source remains
read-only in the UI; a saved Vietnamese edit is written only to
`book_chapters.translated_text`.

## Local model and configuration

Recommended default model: **`hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M`**
through Ollama. Default context size is **8192 tokens** and default temperature
is **0.3**. The project targets the existing
local hardware (Intel Core i7-12500H, 16 GB RAM, and an RTX 3050 Laptop GPU
with 4 GB VRAM); Ollama's
automatic CPU/GPU offloading is retained. NovelTrans does not force the model
fully onto the GPU. A local Sailor2 smoke test through `TranslationService`
used an original four-paragraph observatory/map/dialogue passage. Most glossary
terms and Julian's address to Elena were followed, but the model translated
`The Boundary` as “biên giới” instead of “Ranh Giới”, Elena used Julian's name
instead of “cậu”, and the output added an unsupported heading and Markdown
styling. The requested chapter passage was not used because its text was not
supplied. This is one quality check, not a guarantee or performance benchmark;
review glossary and address-form compliance manually.

The backend reads `.env` at the project root without overriding environment
variables already set in the process. Defaults and supported overrides:

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_MODEL` | `hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M` | Ollama model tag |
| `OLLAMA_CONTEXT_TOKENS` | `8192` | Ollama `options.num_ctx` |
| `OLLAMA_TEMPERATURE` | `0.3` | Ollama `options.temperature` |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama base URL |
| `OLLAMA_TIMEOUT_SECONDS` | `600` | Request timeout |

Use `.env.example` as a template only when no project `.env` already exists.
Shell environment values take precedence. No external inference or translation
service is configured. If the endpoint is changed, source text and context are
sent to that configured address.

## Streaming contract

`POST /books/{book_id}/chapters/{chapter_id}/translate/stream` returns
`Content-Type: text/event-stream`:

```text
event: delta
data: {"text":"translated fragment"}

event: completed
data: {"chapter":{...},"metrics":{...}}

event: error
data: {"message":"...","status":502}
```

`delta` payloads contain only new text, including paragraph separators between
translation chunks. The `completed` event includes the persisted chapter and
available Ollama counts/durations aggregated across chunks. Tokens per second
are calculated only when both `eval_count` and a positive `eval_duration` exist:
`eval_count * 1,000,000,000 / eval_duration` (Ollama durations are nanoseconds).
Missing measurements are stored as null and are not fabricated. `error` is
emitted for provider failures; a browser abort closes the stream and does not
mark partial content completed.

The current prompt version is `novel-translation-v12`. It directs the model to
apply every glossary mapping exactly, prioritize chapter-level entries only
when they conflict with book-level entries, use dialogue pronouns consistent
with described gender/relationships/rank, avoid redundant Vietnamese
possessives, translate all ordinary source wording, avoid inventing plot
details, and return plain text without Markdown formatting. Redundant `**` bold
markers are removed consistently from both sync and streamed output. The
prompt preserves source novel prose and forbids parenthetical speaker
directions or invented gesture/tone descriptions. It requires translation only
of `<source_text>` and prohibits copying from the reference-only `<context>` or
`<previous_translation>` sections. Vietnamese context may
specify dialogue forms as `xưng` (speaker's first-person form) and `gọi` (form
used for the addressee). The output still requires human review.

Both synchronous and streaming results pass through the same boundary cleanup:
an invented opening line under 80 characters ending in a colon is removed
unless the source's opening paragraph also ends in a colon, and a final
parenthetical paragraph/line is removed unless the source ends with a
parenthetical sentence. Streaming persists and includes the cleaned result in
`completed`. The user prompt ends with a short Vietnamese instruction to return
only the translation for `<source_text>`, with no heading or commentary.

`PATCH /books/{book_id}/chapters/{chapter_id}/context` replaces only that
chapter's user-authored context notes. It does not update the source or
translation.

`GET /books/{book_id}/context` reads book-level context.
`PATCH /books/{book_id}/context` replaces only book-level context. Both context
endpoints accept `{"context_notes":"..."}` and do not update source or
translation. Missing books or chapters return 404; invalid or over-limit context
returns an explicit validation error.

`POST /books/{book_id}/chapters` accepts optional `insert_at` (1-based). When
provided, it inserts at that position and shifts subsequent chapters while
renumbering the book in one SQLite transaction. Without it, the existing
`chapter_number` behavior is preserved. `insert_at` cannot exceed the next
position after the current list.

`DELETE /books/{book_id}/chapters/{chapter_id}` returns 204 after deleting the
chapter and compacting the remaining chapter numbers in one SQLite transaction.
Missing books or chapters return 404.

In the context inspector, the book and chapter note-entry forms start empty.
Saving appends the newly entered notes to the existing scope notes and clears
the entry form. The “Đã lưu” view shows both persisted scopes and provides
explicit edit and confirmed delete actions; editing replaces saved notes, while
deleting clears that scope.

## Post-editing and export

`PATCH /books/{book_id}/chapters/{chapter_id}/translation` accepts
`{"translated_text":"..."}` after a translation has been saved. It updates the
translation and its completion/error/update metadata only; `source_text`,
chapter context, book context, model identity, and prompt identity are not
rewritten. A chapter without a saved translation returns 409. Empty or
whitespace-only edits are rejected. Each manual edit increments an additive
SQLite `revision` value. AI translation completion uses a compare-and-swap
revision check, so a manual edit saved while a sync or streaming translation
is running prevents the late AI result from overwriting it.

`GET /books/{book_id}/export?format=txt|md` downloads every completed
translation in chapter order. Adding `chapter_id` exports only that chapter.
The attachment includes book/chapter headings and translated prose only; source
text and context notes are not exported. A book or chapter without a completed
translation returns 409. Filenames are sanitized, and `format` accepts only
`txt` or `md`. Manual editing replaces the current translation; edit history
and undo are not implemented.

## Database compatibility

Existing SQLite tables are retained. The database initializer adds nullable
Ollama metric columns with `ALTER TABLE` when they are absent. No existing
chapter text or translation is rewritten by this migration. Post-edit and
export use existing columns and require no schema change.

The initializer creates `books.context_notes TEXT NOT NULL DEFAULT ''` for new
databases and adds the same column with an additive `ALTER TABLE` for existing
databases. Existing books receive an empty context value. Parameterized SQL
isolates updates by book ID and chapter ID.

## Context boundaries and limits

Book-level and chapter-level context are limited to 20,000 characters each.
Combined effective context is limited to 40,000 characters. Pydantic/API
validation and the translation service reject overflow before provider
invocation. Overflow is never silently truncated and returns an actionable error.
There is no exact tokenizer preflight for the complete prompt.

The prompt separates its inputs using XML-like tags:

```text
<context>
[Book-level context — applies across the book]
[Chapter-level context — overrides or specializes book-level context]
</context>
<previous_translation>
Up to two immediately preceding translated paragraphs, for continuity only
</previous_translation>
<source_text>
The English passage to translate in this request
</source_text>
```

Chapter-level instructions take precedence only for explicit conflicts. The
prompt requires natural Vietnamese literary prose, exact adherence to context,
no unintended English left untranslated, and no added facts absent from source
text and user context. Sync and stream translation use the same composition
path and prompt version. The model is instructed not to reproduce any content
from the context or previous-translation sections.

## Chunked translation

Long chapters are split into sequential chunks by paragraph boundaries, aiming
for approximately 2,000 source characters per chunk. Paragraph separators are
preserved when translated chunks are joined. An unusually long single paragraph
is split again at sentence boundaries such as `. `, `! `, or `? `; if a sentence
is itself too long, the split falls back to a word boundary. Every chunk gets
the full book-level and chapter-level notes plus up to two immediately preceding
translated paragraphs as read-only sliding context. The sync endpoint returns
only after all chunks complete. The stream endpoint emits chunk output as
successive `delta` events, but saves the assembled translation only after the
final chunk succeeds. Failure or cancellation leaves any existing translation
unchanged.

## Local setup

1. Install Ollama and run
   `ollama pull hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M`.
2. From `backend/`, run:

   ```powershell
   uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. From `frontend/`, run `npm install` once and then `npm run dev`.
4. Open `http://127.0.0.1:5173`, create a book and chapter, add any manual
   context, and start the streamed translation.

Run backend tests from `backend/` with `uv run pytest -q`; build the UI from
`frontend/` with `npm run build`.

## Current limitations

- Context is manually authored at book and chapter scope; there is no automatic
  character/relationship extraction or unreviewed AI memory.
- Automatic relationship extraction, RAG/vector search, knowledge graphs,
  and additional providers are explicitly out of scope.
- There is no exact tokenizer preflight. Sentence and word-boundary splitting
  keeps source chunks near the target size, but context limits or model
  context size can still require additional manual or provider-side handling.
- Streaming progress reflects received output, not a predicted percentage of
  completion.
- Partial streamed output is not saved or available as an edit history after
  cancellation or failure.
- Model output still requires human review for literary voice and consistent
  Vietnamese address terms. An exploratory smoke attempt with less explicit
  English prose notes used `Tôi` for Julian; a follow-up with structured
  Vietnamese `xưng`/`gọi` mappings followed the requested forms. A single
  successful sample does not ensure every chapter will follow every rule.
- Ollama runs locally by default. Keep its unauthenticated API bound to a
  trusted local interface.
