# NovelTrans backend

FastAPI backend for the local-first English-to-Vietnamese translation
workspace. The browser talks to FastAPI; only the backend connects to Ollama.

## Run locally

Install Ollama and pull the recommended model if it is not already available:

```powershell
ollama pull hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M
```

From `backend/`, start the API:

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend reads environment values from the project-root `.env` file and
does not override values already present in the process environment. Defaults:

```dotenv
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M
OLLAMA_TIMEOUT_SECONDS=600
OLLAMA_CONTEXT_TOKENS=8192
OLLAMA_TEMPERATURE=0.3
```

`OLLAMA_CONTEXT_TOKENS` and `OLLAMA_TEMPERATURE` are sent in every Ollama chat
request as `options.num_ctx` and `options.temperature`. Ollama chooses its own
CPU/GPU split. Use a private local endpoint; changing `OLLAMA_BASE_URL` changes
where source chapters and manual context notes are sent.

## API

- `POST /books`, `GET /books`
- `GET /books/{book_id}/context`
- `PATCH /books/{book_id}/context`
- `POST /books/{book_id}/chapters`
- `GET /books/{book_id}/chapters`
- `PATCH /books/{book_id}/chapters/{chapter_id}/context`
- `PATCH /books/{book_id}/chapters/{chapter_id}/translation`
- `GET /books/{book_id}/export?format=txt` or `?format=md` (optional `chapter_id`)
- `POST /books/{book_id}/chapters/{chapter_id}/translate` (non-streaming compatibility)
- `POST /books/{book_id}/chapters/{chapter_id}/translate/stream`
- Existing `POST /chapters` remains available.

Both translation endpoints process long chapters in sequential chunks of
approximately 2,000 characters, grouped on paragraph boundaries so sentences
and paragraphs are not split. Each chunk receives the full book/chapter context
plus up to two just-translated paragraphs as read-only continuity context.
Streaming emits each chunk through successive `delta` events; a translation is
persisted with status `completed` only after every chunk succeeds. Ollama JSONL
records are decoded incrementally. Disconnects close the active Ollama stream
and never save partial text. Successful stream results include Ollama
prompt/evaluation counts and durations when supplied. Token generation rate is
derived from `eval_count / eval_duration`; absent metrics remain absent.

Book and chapter context are user-authored and persisted in SQLite. Book context
applies across all chapters of a book; chapter context adds or overrides it for
one chapter. Context updates do not change source text or translations.

The translation system prompt is version `novel-translation-v12`. It enforces
exact context/glossary mappings, chapter-level precedence for conflicts,
contextual Vietnamese dialogue pronouns, minimal redundant possessives, and
source fidelity without leftover English or invented details. It requires plain
text without Markdown, strips redundant bold markers, and forbids invented
parenthetical stage directions. User prompts isolate notes, read-only previous
translation, and the only source text to translate in `<context>`,
`<previous_translation>`, and `<source_text>` tags. The recommended default
model and temperature are `hf.co/bartowski/Sailor2-8B-Chat-GGUF:Q4_K_M` and
`0.3`.

A local Sailor2 smoke test through `TranslationService` used an original
four-paragraph observatory/map/dialogue passage. Most glossary terms and
Julian's address to Elena were followed, but the model translated `The Boundary`
as “biên giới” instead of “Ranh Giới”, Elena used Julian's name instead of
“cậu”, and the output added an unsupported heading and Markdown styling. The
named chapter passage was not used because its text was not supplied. This
single check is not a quality guarantee; review glossary terms and address forms.

The translation PATCH accepts `{"translated_text":"..."}` only after a saved
translation exists. It changes the translated text and completion metadata
without touching `source_text` or chapter/book context. Export returns an
attachment in TXT or Markdown; omit `chapter_id` for the whole book, or provide
it for one chapter. Only completed translations are included. Exports never
include source text or context notes, and no SQLite schema changes are needed.

Each scope is limited to 20,000 characters and combined effective context is
limited to 40,000 characters. Overflow is rejected with HTTP 422 before provider
invocation. The SQLite initializer adds `books.context_notes` and nullable
performance columns to existing tables with non-destructive `ALTER TABLE`
statements.

The React workspace keeps the source read-only and lets users edit and save the
Vietnamese translation after generation. It provides chapter/book TXT and
Markdown downloads; unsaved edits must be saved before export.

Run tests with:

```powershell
uv run pytest -q
```
