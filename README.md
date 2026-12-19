# NovelTrans

NovelTrans is a local-first English-to-Vietnamese literary translation workspace.
It manages books and chapters, streams chapter translations from Ollama, and
uses user-authored context notes for names, relationships, gender, forms of
address, terminology, and other instructions. It also supports manual
translation edits and TXT/Markdown exports. Automatic relationship extraction
is not implemented.

Context has two scopes: book-level notes apply across all chapters, while
chapter-level notes specialize or override book-level instructions for one
chapter. The UI provides a read-only effective-context preview before translation.

## Requirements

- Python 3.12+
- Node.js 22+
- [Ollama](https://ollama.com/) with the recommended default model
  `hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M`

## Start the application

1. Install Ollama and download the recommended model:

   ```powershell
   ollama pull hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M
   ```

2. Configure the backend if needed. The backend reads the project-root `.env`
   file without overriding environment variables already set in the shell.
   Copy `.env.example` to `.env` only if you do not already have a `.env` file.
   The defaults are:

   ```dotenv
   OLLAMA_MODEL=hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M
   OLLAMA_CONTEXT_TOKENS=8192
   OLLAMA_TEMPERATURE=0.3
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_TIMEOUT_SECONDS=600
   ```

   Each value can instead be set in the backend process environment. The context
   size and temperature are sent as `options.num_ctx` and
   `options.temperature`. Ollama retains its automatic CPU/GPU offloading;
   NovelTrans does not force full GPU residency.

3. Start FastAPI from `backend/`:

   ```powershell
   uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. In a second terminal, start React from `frontend/`:

   ```powershell
   npm install
   npm run dev
   ```

5. Open `http://127.0.0.1:5173`.

The browser sends requests only to FastAPI. Translation text and manual context
are sent by the backend to the configured Ollama endpoint; no external
translation or inference API is used. If `OLLAMA_BASE_URL` is changed, chapter
text and context notes go to that configured address. Keep Ollama on a trusted
local network.

## Translation streaming

`POST /books/{book_id}/chapters/{chapter_id}/translate/stream` responds as
Server-Sent Events. `delta` events contain `{ "text": "..." }`,
`completed` contains the saved chapter and any Ollama performance statistics,
and `error` contains a message and HTTP-style status. Long chapters are
translated sequentially in approximately 2,000-character chunks grouped at
paragraph boundaries. Each chunk receives the book/chapter notes and up to two
previously translated paragraphs for continuity. Both endpoints persist a new
translation only after every chunk succeeds. Closing the browser request
cancels the stream; partial text is not persisted.

The existing non-streaming
`POST /books/{book_id}/chapters/{chapter_id}/translate` remains available.
`GET /books/{book_id}/context` reads the selected book's context notes.
`PATCH /books/{book_id}/context` replaces only that book's context notes.
`PATCH /books/{book_id}/chapters/{chapter_id}/context` updates only user-authored
context notes and never modifies the source chapter.

The current system prompt is `novel-translation-v12`. It gives exact glossary
mappings priority, applies chapter-level overrides only to conflicting
book-level entries, guides dialogue pronouns from character context, avoids
redundant Vietnamese possessives, and prohibits untranslated source phrases or
invented plot details. It also requires plain text without Markdown and strips
redundant bold markers from model output. It preserves novel prose and forbids
invented parenthetical speaker directions. Each prompt separates context,
read-only previous translation, and the sole source text to translate using
`<context>`, `<previous_translation>`, and `<source_text>` tags. The model is
told never to copy context or previous translation into its output. The
recommended local model and default temperature are
`hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M` and `0.3`, respectively.

A local Sailor2 smoke test through `TranslationService` used an original
four-paragraph observatory/map/dialogue passage. Most glossary terms and
Julian's address to Elena were followed, but the model translated `The Boundary`
as “biên giới” instead of “Ranh Giới”, Elena used Julian's name instead of
“cậu”, and the output added an unsupported heading and Markdown styling. The
named chapter passage was not used because its text was not supplied. This
single check is not a quality guarantee; review glossary terms and address forms.

After a translation exists, `PATCH /books/{book_id}/chapters/{chapter_id}/translation` saves a manually edited
`translated_text` without changing `source_text` or either context field.
`GET /books/{book_id}/export?format=txt` or `?format=md` downloads completed
translations for the book. Add `chapter_id` to export only that chapter. Exports contain
translated prose and chapter headings, not source text or context notes; a
translation must be saved before it can be exported. Manual edits replace the
saved translation; edit history and undo are not currently provided.

Book and chapter context are limited to 20,000 characters each. Combined
context cannot exceed 40,000 characters. The API rejects overflow with a clear
422 validation error before provider invocation; it never silently truncates
notes.

## Tests

Run backend tests from `backend/`:

```powershell
uv run pytest -q
```

Build the frontend from `frontend/`:

```powershell
npm run build
```

The backend suite contains migration, context isolation, overflow, sync/stream,
source immutability, provider-failure, prompt-fidelity, post-edit, and export
coverage. Ollama is not required for the automated tests. Model output still
requires human review; prompt instructions cannot guarantee a perfect
translation.

See [the local translation MVP architecture](docs/design/LOCAL_TRANSLATION_MVP.md)
for design decisions, API details, and current limitations.
