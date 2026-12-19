# NovelTrans Agent Plan

All tasks are pending. Execute them in dependency order; tasks 5 and 6 can run in parallel after task 4 is complete.

## 1. Auditing the current MVP and freezing acceptance criteria

- **ID:** `audit-current-mvp`
- **Status:** pending
- **Depends on:** none

**Description**

AGENT BRIEF — Audit only; do not implement. Work in novel-trans only. Clean-room constraint: do not copy, port, or adapt Glossarion source code, tests, prompts, or UI; use this repository and the agreed functional requirements only. Inspect README.md, docs/design/LOCAL_TRANSLATION_MVP.md, backend/app/api/books.py, backend/app/api/chapters.py, backend/app/db/database.py, backend/app/schemas/, backend/app/services/, backend/tests/, and frontend/src/App.jsx plus style.css. Verify current book/chapter CRUD, chapter-scoped manual notes, Ollama sync/stream translation, source immutability, save-on-success behavior, and current frontend flow. Run `uv run pytest -q` from backend/ and `npm run build` from frontend/; report exact pass/fail and any baseline failures. Deliver an agent response listing existing behavior, genuine gaps, likely impacted files, and acceptance criteria for the remaining tasks. Do not expose .env values or edit unrelated files.

## 2. Designing the book and chapter context model

- **ID:** `design-book-context`
- **Status:** pending
- **Depends on:** `audit-current-mvp`

**Description**

AGENT BRIEF — Produce a concise implementation design; do not modify code. Work in novel-trans only and do not copy/adapt Glossarion implementation. Read the audit result and current schemas/database/services. Define the smallest model that adds persistent book-level, user-authored context while retaining existing chapter context as a chapter-specific addition/override. Prefer simple text/sections over a new knowledge graph or extraction pipeline. Specify API shapes, validation/size limits, prompt labeling and precedence, how book isolation is guaranteed, and safe additive SQLite migration behavior. Define overflow behavior explicitly: never silently truncate notes; reject with a clear actionable error before inference if the agreed limit is exceeded. Keep source text and saved translations unchanged on context edits. Deliver a brief design, impacted files, migration/test plan, and decisions needed by implementation agents. Automatic extraction, RAG/vector search, unreviewed AI memory, and new providers are out of scope.

## 3. Persisting book context with backward-compatible APIs

- **ID:** `persist-book-context`
- **Status:** pending
- **Depends on:** `design-book-context`

**Description**

AGENT BRIEF — Implement persistence and API from the approved context design. Work only in novel-trans; do not reuse Glossarion code. Inspect and update backend/app/db/database.py, backend/app/schemas/books.py (and related schemas only if required), backend/app/api/books.py, and focused backend tests. Add an additive SQLite migration for book-level manual context; preserve all existing books, chapters, chapter notes, source text, and translations. Add the smallest GET/update API for a book context, validate book ownership/existence and input limits, use parameterized SQL, and return explicit 404/validation errors. Editing context must not alter source text, translated_text, translation_status, or translation timestamps. Add tests for a pre-existing database without the new column, round-trip persistence, missing book, input validation, and no mutation of chapter content. Run `uv run pytest -q` from backend/.

## 4. Composing bounded context for each chapter

- **ID:** `compose-chapter-context`
- **Status:** pending
- **Depends on:** `persist-book-context`

**Description**

AGENT BRIEF — Implement the context composition boundary from the approved design in novel-trans only; do not port Glossarion modules or prompts. Inspect backend/app/services/context.py, translation.py, translation_provider.py, API call sites, schemas, and existing tests. Extend or replace the manual-only context provider with a typed composition path for book-level notes plus existing chapter notes. Label the scopes clearly in the model prompt; chapter notes take precedence when they explicitly conflict, but do not infer facts. Use the same composition logic for synchronous and streamed translation. Enforce the agreed documented size limit without silent truncation; fail before the provider call with a useful validation error. Update prompt version/metadata if prompt semantics change. Add focused tests for empty context preserving old prompt behavior, correct inclusion/precedence, per-book isolation, over-limit rejection before provider invocation, and sync/stream prompt parity. Do not add a tokenizer or dependency unless the approved design requires it.

## 5. Integrating controlled context into chapter translation

- **ID:** `integrate-context-stream`
- **Status:** pending
- **Depends on:** `compose-chapter-context`

**Description**

AGENT BRIEF — Integrate the context composer into NovelTrans translation endpoints and harden save semantics; work only in novel-trans and do not copy Glossarion code. Update backend/app/api/books.py and related service/schema tests only as needed. Ensure both non-streaming and SSE endpoints pass the correct book context and chapter notes into one TranslationService path. Preserve existing provider abstraction and SSE event contract. On provider error, invalid/incomplete stream, or client cancellation, never save partial text over the last completed translation; emit/report errors using existing conventions and keep source text unchanged. Save translated text, prompt/model metadata and status only after confirmed completion. Add fake-provider tests for successful sync/stream flows, error before completion, missing terminal success, cancellation/iterator closure when testable, and preserving an existing completed translation. Run backend tests; no live Ollama dependency for automated tests.

## 6. Building book and chapter context editing UI

- **ID:** `build-context-ui`
- **Status:** pending
- **Depends on:** `persist-book-context`, `compose-chapter-context`

**Description**

AGENT BRIEF — Add a minimal, accessible context editor to the existing NovelTrans workspace; work only in novel-trans and do not copy Glossarion UI. Inspect frontend/src/App.jsx, frontend/src/style.css, and the current API calls before editing. Add book-level notes that persist for the selected book and retain the existing per-chapter notes editor. Make scope obvious, provide save/loading/error feedback, and avoid sending stale context after switching books or chapters. Show the effective context for the selected chapter before translation (read-only preview is sufficient); do not mutate source text or translation when notes are edited. Keep the existing translation and streaming UX intact, and avoid unrelated redesign/dependencies. Build the frontend with `npm run build` from frontend/ and report changed files and UI behavior.

## 7. Validating context isolation and translation quality

- **ID:** `validate-workflow`
- **Status:** pending
- **Depends on:** `integrate-context-stream`, `build-context-ui`

**Description**

AGENT BRIEF — Validate the completed NovelTrans context workflow; fix only regressions introduced by these tasks and do not import Glossarion code. Add/adjust focused backend tests for migration preservation, book/chapter context composition and precedence, cross-book isolation, over-limit handling, source/translation immutability, synchronous/streamed parity, provider failure/incomplete stream/cancellation, and prior completed translation preservation. Check the frontend save/error/book-switch behavior and run `uv run pytest -q` from backend/ plus `npm run build` from frontend/. If Ollama is installed and configured, run a small three-chapter local smoke test using manually entered notes; otherwise report that smoke test as not run, not as passed. Summarize evidence and any remaining known risks; do not claim broad quality benchmarking from a tiny sample.

## 8. Documenting and preparing the MVP release

- **ID:** `document-mvp-release`
- **Status:** pending
- **Depends on:** `validate-workflow`

**Description**

AGENT BRIEF — Complete user/developer documentation for the NovelTrans MVP; work only in novel-trans and do not copy Glossarion documentation text. Update README.md and docs/design/LOCAL_TRANSLATION_MVP.md to describe book-level and chapter-level notes, precedence, context limits/overflow errors, endpoints, additive migration, local Ollama data flow/privacy, setup, exact test/build commands, known limitations, and explicit exclusions (automatic relationship extraction, RAG/vector search, extra providers). Verify every documented behavior against code and validation results. Do not create planning notes or claim unrun tests. Report the documentation changes and final run commands.
