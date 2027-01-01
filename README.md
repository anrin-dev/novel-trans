# TransWeave

TransWeave is a local-first English-to-Vietnamese literary translation workspace.
It manages books and chapters, streams chapter translations from Ollama, and
uses user-authored or hybrid-extracted context notes for names, relationships, gender, forms of
address, terminology (6 categories + interactive SVG pronoun graph), and other
instructions. It also supports manual translation edits with version history,
debounced auto-save, consistency audits, single-account local auth, and TXT/Markdown exports.

Context has two scopes: book-level notes apply across all chapters, while
chapter-level notes specialize or override book-level instructions for one
chapter. The UI provides a read-only effective-context preview before translation.

## Requirements

- Python 3.12+
- Node.js 22+
- [Ollama](https://ollama.com/) with the final fine-tuned model
  `transweave-sailor2-8b-v2:q5_k_m` (built from `sail/Sailor2-8B-Chat`, Apache 2.0;
  weights stored outside git in `C:\NovelTrans\models\sailor2_8b_v2\`).

## Start the application

1. Register the fine-tuned model in Ollama (or pull the base model for smoke testing):

   ```powershell
   cd C:\NovelTrans\models\sailor2_8b_v2
   ollama create transweave-sailor2-8b-v2:q5_k_m -f Modelfile
   ```

2. Configure the backend if needed. The backend reads the project-root `.env`
   file without overriding environment variables already set in the shell.
   Copy `.env.example` to `.env` only if you do not already have a `.env` file.
   The defaults are:

   ```dotenv
   OLLAMA_MODEL=transweave-sailor2-8b-v2:q5_k_m
   OLLAMA_CONTEXT_TOKENS=8192
   OLLAMA_TEMPERATURE=0
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_TIMEOUT_SECONDS=600
   ```

   Optionally set `GEMINI_API_KEY` (and `GEMINI_EXTRACTION_MODEL=gemini-3.5-flash-lite`)
   to accelerate context extraction (~1.3s/call); if unset or unreachable,
   extraction automatically falls back to local Ollama.

   Each value can instead be set in the backend process environment. The context
   size and temperature are sent as `options.num_ctx` and
   `options.temperature`. Ollama retains its automatic CPU/GPU offloading;
   TransWeave does not force full GPU residency.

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

The current system prompt is `novel-translation-v13` (shared canonical `<context>` / `<source>`
format from `backend/app/services/context.py`, matching QLoRA training character-for-character).
Chunking uses `SOFT_CHUNK_PARAGRAPHS = 10`, `MAX_CHUNK_PARAGRAPHS = 14`, single-line
`previous:` continuity (≤ 220 chars), chunk-scoped term filtering, and structural sanitizers.
The final official model is `transweave-sailor2-8b-v2:q5_k_m` at `temperature = 0`.
See [`experiments/frozen_test/THESIS_FINAL_METRICS.md`](experiments/frozen_test/THESIS_FINAL_METRICS.md)
for the frozen 5-model benchmark, McNemar tests, real chapter evaluation, and known limitations.

After a translation exists, `PATCH /books/{book_id}/chapters/{chapter_id}/translation` saves a manually edited
`translated_text` with optimistic concurrency (`expected_text_version`) and snapshot versioning
(`chapter_versions`, max 50 per chapter, with restore support).
`GET /books/{book_id}/export?format=txt` or `?format=md` downloads completed
translations for the book. Add `chapter_id` to export only that chapter. Exports contain
translated prose and chapter headings, not source text or context notes; a
translation must be saved before it can be exported.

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
