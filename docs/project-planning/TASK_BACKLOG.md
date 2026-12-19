# NovelTrans MVP Implementation Backlog

> **Scope:** planning only. No application, database, or Git changes are made by this document. `MVP_ARCHITECTURE.md` is the approved design reference and is intentionally unchanged.

## 1. Delivery gates and unresolved decisions

The current backend Git root has no commits and contains untracked backend files. Frontend and docs are outside that root. The current branch is `planning/task-02a`. No task may assume a root integration branch called `main` or assume a first commit exists.

The following items are blockers, not choices for an implementation Agent:

| Blocker | Must be resolved by | Blocks |
|---|---|---|
| Select root integration/base branch and decide whether/when to create the first root commit; G00 must preserve the unborn state and cannot create that commit without explicit authorization | User before G00 execution and before G01 branching | G00 and all branches/merges after migration |
| Stable ID format; public validity key (`chapter_id` or `chapter_number`); evidence excerpt/offset storage; DB migration/legacy-data policy; uniqueness/index/FK rules | User through G01 | G01 completion and all schema/API implementation |
| Replacement/version representation; conflicting approved fact behavior; character `merged/inactive` scope | User through G01 | G01, G02, review/API, retrieval, UI |
| API route and payload details; error envelope; owner authorization; alias/evidence minimum; proposed-record editing and review transition details; whether/how extraction is invoked from the product | User through G02 | G02 completion and implementation |
| Context ordering vs manual notes, conflict precedence, budget/truncation policy and exact token estimator | User before G02/G03 close; benchmark informs but does not decide | G02 where relevant, G03, CTX-02, TR-01 |
| Ollama extraction structured-output strategy: current provider lacks `format`; one schema request returned HTTP 400; generation unverified | User after BM-01 evidence, or explicit strategy approval | EXT-01 |

`G01` and `G02` may produce options and a list of decisions, but must stop before locking an unresolved choice. A blocked task returns a concise decision request and does not implement a guessed substitute.

## 2. Task inventory

Sizes: **S** small, **M** medium, **L** large. Priorities use P0/P1/P2 from the approved planning brief.

| ID | Priority | Size | Batch | Depends on | Status / exclusive ownership summary |
|---|---:|:---:|---:|---|---|
| G00 | P0 | M | 0 | User-selected root branch/migration procedure | Git metadata migration only |
| G01 | P0 | M | 0 | G00 | Database contract document |
| G02 | P0 | M | 0 | G01 | API contract document |
| G03 | P0 | M | 0 | G01, G02 | Synthetic shared fixtures |
| DB-01 | P0 | M | 1 | G00-G03 | `database.py`, migration tests |
| DB-02 | P0 | L | 2 | DB-01 | KB repository service and tests |
| DB-03 | P0 | M | 2 | DB-01 | KB Pydantic schemas and tests |
| EV-01 | P0 | M | 1 | G03 | Evaluation annotation schema/guideline/data |
| FE-00 | P1 | M | 1 | G00 | Refactor existing frontend shell without behavior change |
| FE-01 | P1 | M | 2 | G02, FE-00 | Frontend KB API client |
| EV-02 | P0 | M | 2 | EV-01 | Extraction/relation/addressing metrics |
| KB-01 | P0 | L | 3 | DB-02, DB-03, G02 | KB API and review lifecycle |
| KB-02 | P0 | M | 3 | DB-02, DB-03, G02 | Extraction proposal validation/orchestration |
| EXT-01 | P0 | L | 3 | KB-02, BM-01, explicit user strategy approval | Ollama extraction adapter; blocked pending strategy |
| CTX-01 | P0 | M | 3 | DB-02, G01 | Approved, directed, chapter-valid retrieval |
| FE-02 | P1 | M | 3 | FE-01, G02 | Character/alias UI |
| FE-03 | P1 | M | 3 | FE-01, G02 | Directed relation/addressing UI |
| FE-04 | P1 | M | 3 | FE-01, G02 | Evidence inspection/context preview UI |
| BM-01 | P1 | M | 1 | G00 | Synthetic local Ollama benchmark |
| CTX-02 | P0 | L | 4 | CTX-01, BM-01, decisions above | Context Builder, budget and conflict handling; blocked pending decisions |
| TR-01 | P0 | L | 4 | KB-01, CTX-02 | Translation integration, preview API, streaming compatibility |
| EV-03 | P0 | L | 4 | EV-01, EV-02, TR-01, BM-01 | Translation consistency/baselines |
| FE-05 | P1 | M | 4 | FE-02, FE-03, FE-04, TR-01 | Integrate KB workspace with reader |
| EXT-02 | P0 | M | 4 | EXT-01, KB-01, KB-02, G02 extraction-trigger approval | Extraction proposal API/orchestration; blocked until approved |
| QA-01 | P0 | M | 4 | KB-01, CTX-01, TR-01, FE-05 | Cross-module fake-LLM/regression tests |

**Totals:** 25 tasks: **18 P0**, **7 P1**, **0 active P2 implementation tasks**. P2 features remain deferred extension points, not deleted from the roadmap: relationship graph visualization, advanced confidence calibration, automatic speaker attribution, advanced entity resolution, and complex inference.

## 3. Batch and merge plan

### Batch 0 — Contract first; strictly sequential

Order: **G00 → user decision on initial root commit/base → G01 → G02 → G03**.

- **Parallelism:** none. Do not start implementation branches while a contract task is open.
- **Gate:** G00 preserves backend state and establishes the root metadata boundary without a commit. Because the repository is unborn, the user must then authorize/select a usable initial root base before G01 can branch. G01/G02 decisions must be explicitly accepted; G03 fixtures validate both contracts.
- **Merge order:** G00 is a metadata migration, not a mergeable code commit; it remains uncommitted unless the user separately authorizes an initial commit. Then merge G01, G02, G03 in order into the user-designated integration branch.
- **End condition:** monorepo visibility and a usable user-approved base are verified; database/API/fixture contracts are merged. Any unresolved G01/G02 decision stops the batch.

### Batch 1 — Foundation and early evaluation

Tasks: **DB-01, EV-01, FE-00, BM-01** can run in parallel after Batch 0. The user specified i7-12700H/16 GB/RTX 3050 as the target; BM-01 must report if the measured host differs. Four-agent plan can run all four. Two-agent plan uses two waves: DB-01 + EV-01, then FE-00 + BM-01.

- DB-01 owns only DB initializer/migration code and its own test file.
- EV-01 owns only evaluation format/guideline/synthetic data files.
- FE-00 owns only frontend shell/refactor files.
- BM-01 owns only benchmark script/report files; it must not tune configuration/model.
- **Merge order:** DB-01, EV-01, FE-00, BM-01 (independent changes; merge individually).
- **End condition:** DB migration tests pass; synthetic annotation assets validate; existing frontend builds unchanged; benchmark report includes failures/unknowns without selecting a chunk size.

### Batch 2 — Repository, schemas, API client, metrics

Tasks: **DB-02, DB-03, FE-01, EV-02** are independent after their listed prerequisites.

- **Two agents:** DB-02 + FE-01, then DB-03 + EV-02.
- **Four agents:** all four concurrently.
- **Merge order:** DB-02, DB-03, EV-02, FE-01; rebase dependent tasks on merged contracts.
- **End condition:** repository/schema contracts test cleanly; frontend calls match G02; metric calculations pass synthetic unit tests.

### Batch 3 — KB API, extraction, retrieval and feature panels

Tasks: **KB-01, KB-02, CTX-01, FE-02, FE-03, FE-04**; **EXT-01 is blocked** until user selects extraction strategy. All six active tasks own distinct files.

- **Two agents:** KB-01 + FE-02; then KB-02 + FE-03; then CTX-01 + FE-04.
- **Four agents:** KB-01 + KB-02 + CTX-01 + FE-02; then FE-03 + FE-04.
- **Merge order:** DB-dependent services/API first (KB-01, KB-02, CTX-01), then frontend panels (FE-02, FE-03, FE-04).
- **End condition:** review transitions and validation are covered; approved-only retrieval passes adversarial synthetic tests; panels build against G02 contract. EXT-01 remains explicitly blocked if no approved strategy.

### Batch 4 — Context, translation, evaluation and integration

Order/gates: **CTX-02** cannot start until user resolves context policy and BM-01 evidence is available. Then **TR-01**; then **EV-03, FE-05, QA-01** (EV-03 and FE-05 may work in parallel after TR-01; QA-01 waits for both). The extraction lane **EXT-01 → EXT-02** is independent after its user-approved provider and trigger contracts; EXT-02 also waits for KB-01.

- **Two agents:** CTX-02; then TR-01; then EV-03 + FE-05; finally QA-01. Run EXT-02 only after EXT-01 and KB-01 merge.
- **Four agents:** CTX-02; TR-01; then EV-03 + FE-05; finally QA-01; EXT-02 can run alongside CTX-02 when dependencies are met.
- **Merge order:** CTX-02 → TR-01 → EV-03 / FE-05 → QA-01; independently EXT-01 → EXT-02 after KB-01.
- **End condition:** fake-provider integration tests prove only approved, in-range context reaches translation; empty KB/manual notes remain supported; stream/cancel regressions pass; final build/tests pass.

## 4. Dependency graph and critical path

```mermaid
flowchart LR
    G00 --> G01 --> G02 --> G03
    G03 --> DB01 --> DB02
    DB01 --> DB03
    DB02 --> KB01
    DB03 --> KB01
    DB02 --> KB02
    DB03 --> KB02
    G02 --> KB01
    G02 --> KB02
    DB02 --> CTX01 --> CTX02
    G01 --> CTX01
    BM01 --> CTX02
    KB01 --> TR01
    CTX02 --> TR01 --> EV03
    FE00 --> FE01
    G02 --> FE01
    FE01 --> FE02 --> FE05
    FE01 --> FE03 --> FE05
    FE01 --> FE04 --> FE05
    TR01 --> FE05 --> QA01
    KB01 --> QA01
    CTX01 --> QA01
    G03 --> EV01 --> EV02 --> EV03
    KB02 --> EXT01
    BM01 --> EXT01
    EXT01 --> EXT02
    KB01 --> EXT02
```

**Critical path:** G00 → user-approved initial base → G01 → G02 → G03 → DB-01 → DB-02/DB-03 → KB-01 + CTX-01 → BM-01 and user context-policy decisions → CTX-02 → TR-01 → FE-05 / EV-03 → QA-01. The extraction lane additionally requires user-approved output protocol and trigger: KB-02 → EXT-01 → EXT-02. The earliest blocker is the root branch/no-commit migration procedure; schema, API and context policy decisions are separate gates.

## 5. Branch, merge and ownership rules

- Each task has the branch `feature/<task-id>-<short-name>` specified below.
- **G00 base:** current backend branch `planning/task-02a` (audit recorded an unborn/no-commit repository); G00 must verify this at execution time before any action.
- **All later tasks:** base and merge target are the root integration branch explicitly named by the user after G00 and after a usable initial base exists. **Do not assume `main`.** Until named, these tasks are blocked and must not create branches.
- `frontend/src/features/kb/KnowledgeBaseWorkspace.jsx` is intentionally handed off from FE-00's placeholder to FE-05's implementation after FE-00 merges; the handoff is sequential and never concurrent.
- `backend/app/main.py` is intentionally handed off from KB-01 router registration to EXT-02 extraction-router registration after KB-01 merges; the handoff is sequential and never concurrent.
- No remote push. Commit only when the execution request explicitly asks for a commit; otherwise provide a tested task branch/worktree diff without committing.
- Merge only after that task's post-merge checks. A dependent branch is not merged before its prerequisite.
- Owned files are exclusive. Read-only and forbidden files are explicit in each prompt. No two concurrent tasks own the same file.
- Hot files (`backend/app/api/books.py`, `backend/app/db/database.py`, `backend/app/schemas/books.py`, `backend/app/services/translation.py`, `backend/app/services/translation_provider.py`, `frontend/src/App.jsx`, `frontend/package.json`) are assigned to one task at a time. Avoid edits to `translation_provider.py` and `package.json` unless a separately approved task requires them.

## 6. Copy-ready task prompts

Each block below is an independent Agent prompt. When a prompt is blocked, stop at the blocker; do not implement a guessed alternative.

### G00 — Monorepo Git Migration

1. **Objective:** Move the existing Git metadata boundary from `backend/` to `novel-trans/` while preserving every working file and the existing unborn state.
2. **Context:** Audit records backend-only root, branch `planning/task-02a`, no commits, and untracked backend files. Frontend/docs are outside Git. Do not assume findings remain current; re-check status read-only first.
3. **Dependencies:** User must confirm root integration branch and approve a no-commit migration procedure. G00 must not create the first commit. A later branch/merge task is blocked until the user separately authorizes an initial root commit or chooses another workable base strategy. If unavailable, stop and report blocker.
4. **Branch/merge:** `feature/g00-monorepo-migration`; base `planning/task-02a` (verify at execution); target is the user-selected root integration branch after a usable initial base exists. G00 is not merged/committed unless the user separately authorizes it; no push.
5. **Owned files:** Git metadata location only (`backend/.git` → root `.git`); no source file changes.
6. **Read-only files:** root/backend `.gitignore`, root directory listing, `backend/`, `frontend/`, `docs/` file listings.
7. **Forbidden files:** `.env`, `data/`, novel/source text, `.venv`, `node_modules`; do not stage, commit, push, delete, reset, or alter application files.
8. **Implementation:** Record `git status --short --branch` and metadata locations; check nested `.git`; create a recoverable copy of current Git metadata; perform only the approved metadata move; verify root and each child path resolve to the root; record post-status and rollback steps. Do not initialize a new repo or discard the unborn branch.
9. **Contract references:** This prompt and `MVP_ARCHITECTURE.md` §10; current branch/no-commit evidence in `verification/V1-git-structure.md`.
10. **Tests/commands:** Before move, run `git -C backend status --short --branch` and `git -C backend diff --exit-code`; after move, run `git status --short --untracked-files=all`, `git diff --exit-code`, `git diff --cached --exit-code`, `git rev-parse --show-toplevel`, `git -C backend rev-parse --show-toplevel`, `git -C frontend rev-parse --show-toplevel`, and `git -C docs rev-parse --show-toplevel` from root. No `git add`.
11. **Acceptance:** Root is the only Git root; backend/frontend/docs resolve to it; preexisting files and unborn branch are preserved; before/after status and tracked diff are reported. Because there is no commit baseline, source files will be untracked and `git diff` cannot prove content equality: compare safe path inventories before/after and state this limit. No stage/commit/push.
12. **Definition of Done:** Checks and rollback evidence are reported; if safe migration cannot be proved, restore metadata from the copy and stop.
13. **Out of scope:** Commit creation, code changes, ignore-policy edits, file moves other than approved `.git` metadata, remote operations.
14. **Final report:** old/new root, branch, before/after status, nested-root check, backup/rollback result, unresolved issues.

### G01 — Database Contract Gate

1. **Objective:** Produce and obtain approval for an implementable database contract; do not implement schema.
2. **Context:** Existing SQLite tables are `books`, `chapters`, `book_chapters`; default DB lacks five metrics columns present in initializer. Runtime DB override is unverified.
3. **Dependencies:** G00 and a user-approved usable root base after migration. Must ask the user to resolve ID format, validity key, evidence storage, migration/legacy policy, constraints/indexes, replacement/versioning, and character lifecycle; stop if unanswered.
4. **Branch/merge:** `feature/g01-database-contract`; base and target are the user-selected root integration branch after G00 and an approved initial base; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `docs/project-planning/contracts/DATABASE_CONTRACT.md` only.
6. **Read-only files:** approved architecture, acceptance criteria, project audit, verification reports, `backend/app/db/database.py`.
7. **Forbidden files:** all application code, database files/rows, `.env`, `data/`, source text, other planning documents.
8. **Implementation:** Write exact entity tables/columns/types/nullability, FK/cascade, uniqueness/indexes, status checks, validity semantics, evidence linkage, review/audit metadata, transaction and non-destructive migration plan. Explicitly document old books/chapters and metrics-column compatibility.
9. **Contract references:** `MVP_ARCHITECTURE.md` §§3-5; `ARCHITECTURE_DECISIONS.md` AD-P01 through AD-P04, AD-P07 and open questions.
10. **Tests/commands:** No application tests. Validate table names and each open question against architecture; run `git diff --check` after file is tracked in task branch.
11. **Acceptance:** No unresolved design decision is silently selected; user-approved choices are quoted in decision table; migration covers existing DB without reading rows/content.
12. **Definition of Done:** User has approved the complete contract; otherwise mark BLOCKED and provide exact questions.
13. **Out of scope:** SQLite edits, migrations, code, data inspection, API endpoint decisions.
14. **Final report:** contract path, approved choices, unresolved blockers, confirmation no DB/code was touched.

### G02 — API Contract Gate

1. **Objective:** Freeze KB request/response, routes, errors and review transitions for backend/frontend.
2. **Context:** Existing book/chapter/context/translation routes and SSE must remain compatible. API path options in architecture are proposals, not all final decisions.
3. **Dependencies:** G01 and a user-approved usable root base. Must get user answers to owner authorization, errors, route naming, alias/evidence minimum, edit/replacement/review behavior, and context precedence; stop rather than decide.
4. **Branch/merge:** `feature/g02-api-contract`; base and target are the user-selected root integration branch after G00 and an approved initial base; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `docs/project-planning/contracts/API_CONTRACT.md` only.
6. **Read-only files:** architecture, acceptance criteria, G01 contract, existing `backend/app/api/books.py`, `backend/app/schemas/books.py`, `backend/app/main.py`.
7. **Forbidden files:** application code, database/data, `.env`, source text, other planning docs.
8. **Implementation:** Specify all methods/paths, query/body/response schemas, validation, status codes/error envelope, review transitions, permissions, chapter scoping, evidence retrieval, KB retrieval, context preview, and unchanged translation/SSE contract. Explicitly ask whether extraction is initiated by an API endpoint or another approved product flow; do not add an extraction route unless the user approves that scope.
9. **Contract references:** `MVP_ARCHITECTURE.md` §7 and G01.
10. **Tests/commands:** No app tests. Cross-check every endpoint field with G01 and legacy endpoint signatures; `git diff --check`.
11. **Acceptance:** Frontend/backend can generate the same payload without inference; every error and review transition is specified; unresolved choices remain blockers.
12. **Definition of Done:** User approves contract; otherwise blocked with focused questions.
13. **Out of scope:** Implementing routes/schemas or changing architecture.
14. **Final report:** endpoint inventory, compatibility changes (if any), approvals/blockers.

### G03 — Shared Synthetic Contract Fixtures

1. **Objective:** Add shared synthetic JSON fixtures that exercise approved/rejected proposals, evidence, directed relation and both addressing directions.
2. **Context:** Fixtures are the shared backend/frontend contract examples, not real novel data.
3. **Dependencies:** G01 and G02 approved and merged on the user-selected root base.
4. **Branch/merge:** `feature/g03-shared-fixtures`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `docs/project-planning/contracts/fixtures/*.json` only.
6. **Read-only files:** approved architecture, acceptance criteria, G01, G02.
7. **Forbidden files:** code, DB/data, `.env`, source text, any non-synthetic text.
8. **Implementation:** Create consistent book/chapter/characters/alias/relationship/addressing/evidence/review examples; include one rejected and one approved proposal. Use fake IDs and explicitly artificial excerpts.
9. **Contract references:** G01 and G02 are authoritative; do not invent fields.
10. **Tests/commands:** `python -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('docs/project-planning/contracts/fixtures').glob('*.json')]"`; manually cross-check all referenced IDs and transitions.
11. **Acceptance:** Every JSON parses; references resolve; directional and chapter-valid examples are distinguishable; no real source text.
12. **Definition of Done:** Fixtures pass syntax and cross-reference review.
13. **Out of scope:** Runtime test fixture wiring or schema changes.
14. **Final report:** fixture list, validation commands/results, confirmation synthetic-only.

### DB-01 — Additive Knowledge Base Schema

1. **Objective:** Implement approved G01 schema as additive SQLite initialization/migration.
2. **Context:** Preserve `books`, `chapters`, `book_chapters` and existing translation behavior; do not infer active DB path or inspect application data.
3. **Dependencies:** G00-G03 merged; G01 user-approved. Stop if schema contract is incomplete.
4. **Branch/merge:** `feature/db-01-kb-schema`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/db/database.py`, `backend/tests/test_kb_database.py`.
6. **Read-only files:** G01 schema, `backend/tests/conftest.py`, `backend/tests/test_chapters.py`.
7. **Forbidden files:** `backend/app/api/books.py`, existing tests, DB files under `data/`, `.env`, source content, provider/frontend files.
8. **Implementation:** Add only contracted KB tables, FK/index/unique/check constraints and safe additive migration. Test fresh and legacy schema using temporary in-memory/temp DBs. Do not mutate default DB.
9. **Contract references:** G01 and `MVP_ARCHITECTURE.md` §4.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_database.py tests/test_chapters.py`.
11. **Acceptance:** Fresh initialization is idempotent; legacy translation tables/rows shape remain untouched; invalid cross-book/FK/constraint cases fail; metrics behavior remains.
12. **Definition of Done:** Tests pass, migration is non-destructive and documented in code only where repository convention requires.
13. **Out of scope:** Repository/API, data migration reads, default DB inspection, ORM/dependency additions.
14. **Final report:** schema changes, migration behavior, test results, compatibility notes.

### DB-02 — Knowledge Base Repository

1. **Objective:** Implement typed persistence operations for characters, aliases, directed relationships, addressing, evidence and review audit.
2. **Context:** Repository is the single persistence boundary; routes must not duplicate SQL.
3. **Dependencies:** DB-01 and approved G01.
4. **Branch/merge:** `feature/db-02-kb-repository`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/services/kb.py`, `backend/tests/test_kb_repository.py`.
6. **Read-only files:** database initializer, G01, G03 fixtures, existing DB tests.
7. **Forbidden files:** `database.py`, API routers, `schemas/books.py`, translation files, frontend, actual DB/data.
8. **Implementation:** CRUD/query methods with book scoping, explicit review state, atomic state transition, evidence linkage, uniqueness/conflict behavior exactly per contract. Preserve rejected records and approved history.
9. **Contract references:** G01; no additional semantics may be chosen locally.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_repository.py`.
11. **Acceptance:** Tests cover cross-book rejection, duplicate names not merged, both relation directions independent, both addressing directions independent, evidence linkage, valid review transitions, invalid transitions and chapter validity filters where assigned by G01.
12. **Definition of Done:** Repository methods and tests pass without direct route SQL.
13. **Out of scope:** Pydantic/HTTP, extraction provider, Ollama or frontend.
14. **Final report:** operations implemented, integrity guarantees, tests, blockers.

### DB-03 — Knowledge Base Pydantic Schemas

1. **Objective:** Implement request/response models exactly matching approved G02/G01 contracts.
2. **Context:** Existing `schemas/books.py` is shared with legacy APIs; add KB schemas without changing legacy model behavior.
3. **Dependencies:** DB-01, approved G01/G02.
4. **Branch/merge:** `feature/db-03-kb-schemas`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/schemas/kb.py`, `backend/tests/test_kb_schemas.py`.
6. **Read-only files:** `schemas/books.py`, G01, G02, G03 fixtures.
7. **Forbidden files:** `schemas/books.py`, DB, API, translation, frontend, `.env` and data.
8. **Implementation:** Models, enum/validation and serialization for every KB endpoint; enforce cross-field/range rules possible without DB; keep `null` distinct from unknown/default.
9. **Contract references:** G01/G02 are authoritative.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_schemas.py`.
11. **Acceptance:** Valid fixture payloads parse; blank values, bad ranges, self-relations, invalid statuses and implicit pronoun defaults are rejected/absent as specified.
12. **Definition of Done:** Schema tests pass; no legacy response/request regression.
13. **Out of scope:** DB lookups, HTTP, UI.
14. **Final report:** models, validation cases, test results.

### EV-01 — Annotation Contract and Synthetic Seed Set

1. **Objective:** Start evaluation early with a versioned annotation format, labeling guide and small synthetic seed set.
2. **Context:** Evaluation includes extraction, directed relation, addressing, human review and translation consistency; never include real book content.
3. **Dependencies:** G03; use only approved fields.
4. **Branch/merge:** `feature/ev-01-annotation-contract`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `experiments/evaluation/annotation.schema.json`, `experiments/evaluation/annotation_guidelines.md`, `experiments/evaluation/synthetic_seed.jsonl`.
6. **Read-only files:** G01-G03, architecture evaluation section, acceptance criteria.
7. **Forbidden files:** application code, `data/`, `.env`, real novel text, benchmark outputs.
8. **Implementation:** Define annotation records for character/alias, directed relation, evidence, self-reference/addressee forms, review outcome, and translation consistency; include unknown labels and split metadata; provide only fabricated examples.
9. **Contract references:** `MVP_ARCHITECTURE.md` §9; G01/G03.
10. **Tests/commands:** `python -m json.tool experiments/evaluation/annotation.schema.json`; `python -c "import json,pathlib; [json.loads(line) for line in pathlib.Path('experiments/evaluation/synthetic_seed.jsonl').read_text(encoding='utf-8').splitlines()]"`.
11. **Acceptance:** Each required metric has label fields; unknown is representable; split/book/chapter provenance supports leakage checks; synthetic only.
12. **Definition of Done:** Schema and guideline agree; seed data parses and is internally consistent.
13. **Out of scope:** Training data, real-book annotation, evaluation claims.
14. **Final report:** files, schema version, syntax/cross-reference results.

### FE-00 — Frontend Shell Refactor for Isolated Features

1. **Objective:** Extract the monolithic reader shell enough to make KB panels independently implementable, preserving current behavior.
2. **Context:** `frontend/src/App.jsx` contains most state, API and SSE logic. No frontend test/lint script exists; Vite build is the baseline.
3. **Dependencies:** G00. Do not modify the existing API contract.
4. **Branch/merge:** `feature/fe-00-shell-refactor`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/App.jsx`, `frontend/src/features/kb/KnowledgeBaseWorkspace.jsx` (minimal placeholder only).
6. **Read-only files:** existing `frontend/src/main.jsx`, `frontend/src/style.css`, backend API behavior.
7. **Forbidden files:** `frontend/package.json`, lockfiles, backend, `.env`, data/source content.
8. **Implementation:** Extract a KB workspace mount point and keep existing reader, manual notes, stream parsing, abort/cancel, errors and saved translation behavior unchanged. No new UI feature behavior.
9. **Contract references:** approved architecture §§2-3, 7; acceptance AC-API-04/AC-TR-01/02.
10. **Tests/commands:** From `frontend/`: `npm run build`.
11. **Acceptance:** Build passes; existing flows and SSE event names remain; shell has a single stable KB mount point for later panels.
12. **Definition of Done:** Minimal refactor, no new dependencies, build success.
13. **Out of scope:** Implementing KB screens or changing streaming/provider contracts.
14. **Final report:** extracted boundary, behavior-preservation checks, build result.

### FE-01 — Frontend Knowledge Base API Client

1. **Objective:** Provide typed-by-contract JS API functions for KB requests, centralizing URL/error handling.
2. **Context:** Frontend is React/Vite JavaScript; API routes are frozen only by G02.
3. **Dependencies:** G02, FE-00.
4. **Branch/merge:** `feature/fe-01-kb-api-client`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/api/kb.js`.
6. **Read-only files:** G02, frontend config, existing API fetch conventions.
7. **Forbidden files:** `App.jsx`, CSS, `package.json`/lockfiles, backend, data.
8. **Implementation:** Export functions for characters/aliases, relationship/addressing proposals and reviews, evidence, retrieval, preview. Match G02 exactly; surface HTTP/validation errors instead of success-shaped fallbacks.
9. **Contract references:** G02 only.
10. **Tests/commands:** From `frontend/`: `npm run build`; manually compare exported operations with each G02 endpoint.
11. **Acceptance:** No endpoint/payload is guessed; errors preserve server detail/status; no source text sent outside configured API.
12. **Definition of Done:** API client builds and is ready for independent panels.
13. **Out of scope:** UI components, backend route changes, new packages.
14. **Final report:** exported operations and build/contract validation.

### BM-01 — Synthetic Local Ollama Benchmark

1. **Objective:** Measure prompt/generation/total time and memory across synthetic input lengths on the confirmed target without tuning config.
2. **Context:** Ollama 0.40.19 and `qwen3.5:4b` were observed installed but not loaded; generation success and performance are unverified. Target machine must be user-confirmed.
3. **Dependencies:** G00. Use the specified Intel Core i7-12700H, 16 GB RAM, RTX 3050 Laptop 4 GB target; if the measured host differs, report the discrepancy and do not claim target-hardware results. Do not download/pull models or change settings.
4. **Branch/merge:** `feature/bm-01-ollama-benchmark`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `experiments/benchmark/benchmark.py`, `experiments/benchmark/README.md`.
6. **Read-only files:** Ollama provider/config source and project docs; benchmark only self-generated synthetic prompts.
7. **Forbidden files:** `.env`, novel/data content, config files, model downloads, `translation_provider.py`, hardware tuning.
8. **Implementation:** Script a bounded range of synthetic prompt lengths; record model tag, options, prompt/eval counts and durations, total latency, errors/context failures, and available RAM/VRAM before/after. Never hard-code a chunk-size recommendation. Stop on unknown model/runtime or any prompt that could include user data.
9. **Contract references:** architecture hardware/context sections; accepted G02 must not be changed by this task.
10. **Tests/commands:** `python -m py_compile experiments/benchmark/benchmark.py`; manual run only against local `127.0.0.1` with synthetic text and existing model; if runtime refuses, record exact error, do not retry/pull.
11. **Acceptance:** Raw measurements and environment limits are reproducible; missing metrics remain missing; task alone may recommend chunk/model changes, but changing either requires separate user approval.
12. **Definition of Done:** Report measurements or a bounded failed attempt; no config/model changes.
13. **Out of scope:** Model downloads, changing `num_ctx`, hardware settings, selecting production chunk size without user review.
14. **Final report:** synthetic input sizes, measured fields, failures, host-vs-target comparison, recommendation with uncertainty.

### EV-02 — Extraction and Directional Metrics

1. **Objective:** Implement deterministic scorers for character/alias extraction, directed relationships, relation evidence correctness, addressing forms and review rates.
2. **Context:** Metrics are computed from EV-01 annotation records; no performance claims without a labeled set.
3. **Dependencies:** EV-01.
4. **Branch/merge:** `feature/ev-02-structured-evaluators`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `experiments/evaluation/metrics.py`, `backend/tests/test_evaluation_metrics.py`.
6. **Read-only files:** EV-01 schema/guidelines, G01, acceptance criteria.
7. **Forbidden files:** schema/guideline/fixtures, production code, data, `.env`, source text.
8. **Implementation:** Precision/recall/F1; directed source-target-type accuracy; evidence correctness; self-reference/addressee-form accuracy; honorific error rate; acceptance/rejection/missing-evidence counts. Define zero-denominator and unknown handling explicitly per annotation contract.
9. **Contract references:** EV-01 and `MVP_ARCHITECTURE.md` §9.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_evaluation_metrics.py`.
11. **Acceptance:** Synthetic unit tests prove reverse-edge is not a match, unknown labels do not become false defaults, evidence metric is separate, and rates use explicit denominators.
12. **Definition of Done:** Tests pass and metric definitions accompany code docstrings/API.
13. **Out of scope:** Annotation, model execution, real-world result claims.
14. **Final report:** metric definitions, edge-case behavior, test results.

### KB-01 — Knowledge Base HTTP API and Review

1. **Objective:** Expose character, alias, relationship, addressing, evidence, KB retrieval, and review operations per G02.
2. **Context:** Keep legacy books/chapter APIs unchanged; all KB writes begin proposed and all review transitions are explicit.
3. **Dependencies:** DB-02, DB-03, G02 approved.
4. **Branch/merge:** `feature/kb-01-http-api`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/api/kb.py`, `backend/app/main.py`, `backend/tests/test_kb_api.py`.
6. **Read-only files:** repository, KB schemas, `api/books.py`, G01/G02/G03.
7. **Forbidden files:** `database.py`, `schemas/books.py`, translation files, frontend, database under data, `.env`.
8. **Implementation:** Route handlers call repository only; validate book/chapter/character ownership; implement list/detail/create/update and review transition operations; errors follow G02. No automatic approvals.
9. **Contract references:** G01/G02 and architecture §7.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_api.py tests/test_chapters.py`.
11. **Acceptance:** API tests cover each entity, 404/409/422 cases, cross-book references, rejected exclusion, proposed editing, review state and legacy route compatibility.
12. **Definition of Done:** API tests pass, app router registered, no direct SQL in routes.
13. **Out of scope:** Extraction model calls, translation context injection, frontend.
14. **Final report:** endpoints implemented, error/transition coverage, test results.

### KB-02 — Extraction Proposal Validation

1. **Objective:** Convert an injected extractor result into validated, evidence-linked proposals without approving or persisting malformed facts.
2. **Context:** Extraction output must preserve relation direction and separate each addressing direction. The real Ollama structured-output path is not yet verified.
3. **Dependencies:** DB-02, DB-03, G02; EXT-01 is a separate provider task.
4. **Branch/merge:** `feature/kb-02-extraction-validation`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/services/extraction.py`, `backend/tests/test_extraction.py`.
6. **Read-only files:** KB repository/schemas, G01-G03, `translation_provider.py`.
7. **Forbidden files:** Ollama provider, database initializer, API router, translation path, frontend, `.env`, data/source text.
8. **Implementation:** Define an injected extraction interface, validate IDs/ranges/evidence/types, reject unknown characters or malformed/reversed data, and return proposed records only. Use fake extractor fixtures. No Ollama request or confidence-based approval.
9. **Contract references:** G01/G02, architecture §§4.6 and 9.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_extraction.py`.
11. **Acceptance:** Tests cover malformed JSON-equivalent structures, missing evidence where required, cross-book references, directed edges, independent addressing, null unknown forms, and no auto-approval.
12. **Definition of Done:** Service validates fake outputs and stores no implicit state.
13. **Out of scope:** Real model/provider integration, prompt/chunk design, automatic merge.
14. **Final report:** interface, validation policy, tests, provider blocker status.

### EXT-01 — Ollama Extraction Adapter (Blocked)

1. **Objective:** Add an Ollama extraction adapter only after a supported output strategy is explicitly approved.
2. **Context:** Current translation provider omits `format`; a previous schema request returned HTTP 400 with empty captured body. No structured output success is known.
3. **Dependencies:** KB-02, BM-01, and user approval of exact protocol/prompt/response validation strategy. Until approval, do no implementation and report BLOCKED.
4. **Branch/merge:** `feature/ext-01-ollama-extraction`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/services/extraction_provider.py`, `backend/tests/test_extraction_provider.py`.
6. **Read-only files:** provider/config source, KB extraction service, G01/G02, benchmark report.
7. **Forbidden files:** `translation_provider.py`, `.env`, data/source text, model/config downloads or changes, API/frontend.
8. **Implementation:** Implement only the approved local adapter; strictly parse/validate output and return proposals. No automatic approval. Never send text outside local Ollama.
9. **Contract references:** G01/G02, KB-02, user-approved extraction decision.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_extraction_provider.py`; runtime test only with synthetic text and approved local model.
11. **Acceptance:** Fake transport tests cover malformed/empty/error results; real generation success is reported only if measured; no silent fallback to a different model/format.
12. **Definition of Done:** Approved strategy is implemented and validated, or task remains blocked.
13. **Out of scope:** Pulling models, changing model/config/chunk size, extraction evaluation.
14. **Final report:** approval reference, protocol, synthetic runtime outcome, tests, remaining limits.

### CTX-01 — Approved and Chapter-Valid KB Retrieval

1. **Objective:** Retrieve only approved facts for one book/chapter with explicit edge direction.
2. **Context:** Translation cannot see proposed/rejected facts. Do not infer reverse relationships or addressing.
3. **Dependencies:** DB-02, approved G01 validity semantics.
4. **Branch/merge:** `feature/ctx-01-approved-retrieval`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/services/kb_retrieval.py`, `backend/tests/test_kb_retrieval.py`.
6. **Read-only files:** repository, G01, G03 fixtures, existing `context.py`.
7. **Forbidden files:** repository implementation, DB initializer, API, `translation.py`, provider, frontend, data.
8. **Implementation:** Query exact book; filter approved state and inclusive chapter range; retain directed source/target and speaker/addressee; return conflict candidates without guessing their winner.
9. **Contract references:** G01 and architecture §§5-6.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_retrieval.py`.
11. **Acceptance:** Proposed/rejected/future/expired/cross-book facts are excluded; reversed edge/addressing is never synthesized; unknown forms remain null.
12. **Definition of Done:** Retrieval tests pass and output can be consumed without route SQL.
13. **Out of scope:** Prompt formatting, conflict resolution, token truncation.
14. **Final report:** query rules and test evidence.

### FE-02 — Character and Alias Workspace

1. **Objective:** Build an isolated UI panel for listing, creating/editing characters and reviewing aliases.
2. **Context:** Existing app is a reader; preserve it. Review status is visible and user-controlled.
3. **Dependencies:** FE-00, FE-01, G02.
4. **Branch/merge:** `feature/fe-02-character-alias-ui`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/features/kb/CharacterAliasPanel.jsx`, `frontend/src/features/kb/CharacterAliasPanel.module.css`.
6. **Read-only files:** FE-01 client, workspace shell, G02, shared stylesheet.
7. **Forbidden files:** `App.jsx`, `KnowledgeBaseWorkspace.jsx`, other panels, package manifests, backend.
8. **Implementation:** Render character identity/status and alias list; create/edit proposal and explicit approve/reject; show evidence availability and errors.
9. **Contract references:** G02, AC-KB-01/02/06.
10. **Tests/commands:** From `frontend/`: `npm run build`.
11. **Acceptance:** Proposed is never shown as approved; errors are visible; no automatic merging by matching names; blank values blocked.
12. **Definition of Done:** Panel exports a documented component contract and builds.
13. **Out of scope:** App navigation, backend changes, character merging.
14. **Final report:** operations, status UX and build result.

### FE-03 — Directed Relationship and Addressing Review UI

1. **Objective:** Build panels for directional relationship proposals and independent two-way addressing review.
2. **Context:** Reverse direction is not inferred; unknown forms stay unknown.
3. **Dependencies:** FE-00, FE-01, G02.
4. **Branch/merge:** `feature/fe-03-relations-addressing-ui`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/features/kb/RelationshipAddressingPanel.jsx`, `frontend/src/features/kb/RelationshipAddressingPanel.module.css`.
6. **Read-only files:** API client, workspace shell, G02, FE-02 component contract.
7. **Forbidden files:** `App.jsx`, workspace shell, FE-02 files, package manifests, backend.
8. **Implementation:** Show source→target explicitly, validity and evidence; expose two separate speaker→addressee records and two independent forms; provide review actions.
9. **Contract references:** G02, AC-KB-03/04/06.
10. **Tests/commands:** From `frontend/`: `npm run build`.
11. **Acceptance:** UI never implies symmetry, hides neither unknown field nor review state, and surfaces API errors.
12. **Definition of Done:** Components build and use only FE-01/G02.
13. **Out of scope:** Graph visualization, inference, App integration.
14. **Final report:** component exports, directionality checks, build result.

### FE-04 — Evidence Inspection and Context Preview UI

1. **Objective:** Build isolated evidence detail and translation context preview panels.
2. **Context:** Preview is read-only and does not call Ollama or save a translation.
3. **Dependencies:** FE-00, FE-01, G02.
4. **Branch/merge:** `feature/fe-04-evidence-context-ui`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/features/kb/EvidenceContextPanel.jsx`, `frontend/src/features/kb/EvidenceContextPanel.module.css`.
6. **Read-only files:** FE-01 client, workspace shell, G02, approved architecture.
7. **Forbidden files:** App/workspace shell, other panels, package manifests, backend/data/source content.
8. **Implementation:** Render assertion/chapter/offset/source metadata and synthetic-safe excerpt from API; preview approved context, manual notes, budget/truncation and conflicts exactly as returned.
9. **Contract references:** G02; AC-CTX-05/07 and AC-KB-05.
10. **Tests/commands:** From `frontend/`: `npm run build`.
11. **Acceptance:** No source excerpt fabricated on client; no translation request; unknown budget shown as unknown; conflicts visible.
12. **Definition of Done:** Panels build and report loading/empty/error states.
13. **Out of scope:** Context policy or preview endpoint implementation.
14. **Final report:** display fields and build outcome.

### CTX-02 — Bounded Context Builder (Blocked on Policy)

1. **Objective:** Format retrieval output, manual notes and metadata into bounded translation context.
2. **Context:** Context priority, manual-note precedence, conflict resolution, tokenizer/budget and truncation rules are proposals, not approved defaults.
3. **Dependencies:** CTX-01, BM-01 and explicit user decisions on architecture AD-P04/05/06/09. Do not begin formatting until resolved.
4. **Branch/merge:** `feature/ctx-02-context-builder`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/services/context.py`, `backend/tests/test_context.py`.
6. **Read-only files:** retrieval service, translation service, approved decisions, benchmark report.
7. **Forbidden files:** `translation.py`, `api/books.py`, provider/config, database, frontend, `.env`, data.
8. **Implementation:** Implement only approved ordering/conflict/budget rules; keep manual notes and empty-KB behavior; preserve unknown fields; report truncation and conflict metadata. No fixed chunk size without benchmark and user approval.
9. **Contract references:** G01/G02, `MVP_ARCHITECTURE.md` §6, BM-01.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_context.py`.
11. **Acceptance:** Tests prove approved-only content, identity/direction, priority, conflict behavior, budget/truncation, empty KB/manual notes and no inferred pronouns.
12. **Definition of Done:** Tests pass against accepted policy; otherwise remain blocked.
13. **Out of scope:** Changing decisions, tokenizer/model tuning, provider/API integration.
14. **Final report:** policy reference, budget strategy/limits, tests or exact blocker.

### TR-01 — Context-Aware Translation Integration

1. **Objective:** Connect approved bounded context to existing sync/stream translation and add contract-approved context preview without breaking legacy behavior.
2. **Context:** Existing `books.py` owns translation persistence and SSE; `translation.py` builds prompts; manual notes remain supported; partial results must never persist.
3. **Dependencies:** KB-01, CTX-02 and approved G02. Do not proceed if context policy unresolved.
4. **Branch/merge:** `feature/tr-01-kb-translation-integration`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/api/books.py`, `backend/app/services/translation.py`, `backend/tests/test_translation.py`.
6. **Read-only files:** schemas, KB API/retrieval/context services, provider and existing test fixtures.
7. **Forbidden files:** `translation_provider.py`, `database.py`, `schemas/books.py`, frontend, `.env`, data/source content.
8. **Implementation:** Inject bounded approved KB context into both sync/stream prompts; retain manual notes; implement preview if G02 says so; preserve exact route compatibility, SSE event names, cancellation/stream close, completed-only persistence and metrics.
9. **Contract references:** G02, AC-CTX-01..07, AC-TR-01..04.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_translation.py tests/test_chapters.py`.
11. **Acceptance:** Fake provider captures only approved/in-range facts; KB empty works; manual notes remain; cancellation saves no partial output; completed metrics and legacy response behavior remain.
12. **Definition of Done:** Targeted tests pass; no real Ollama call needed for unit tests.
13. **Out of scope:** Editing Ollama transport, changing model/format, schema migration, frontend.
14. **Final report:** prompt/context changes, compatibility regressions covered, tests.

### EV-03 — Translation Consistency Evaluation

1. **Objective:** Compare zero-shot, manual-notes, approved-KB and KB+manual translation consistency using held-out synthetic or explicitly approved evaluation data.
2. **Context:** Report consistency metrics, not unsupported improvement percentages.
3. **Dependencies:** EV-01, EV-02, TR-01 and BM-01; use synthetic text unless data use is separately approved.
4. **Branch/merge:** `feature/ev-03-translation-consistency`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `experiments/evaluation/translation_consistency.py`, `backend/tests/test_translation_evaluation.py`.
6. **Read-only files:** annotation schema/guidelines, metrics module, translation service contract, benchmark report.
7. **Forbidden files:** application code, `.env`, data/novel content, benchmark script/config, model downloads.
8. **Implementation:** Define paired conditions, held-out split checks and consistency scoring for names, directed relations and forms of address; log model/prompt/context conditions and failures.
9. **Contract references:** architecture §9; AC-EVAL-05/06.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_translation_evaluation.py`; runtime evaluation only on synthetic data and local configured Ollama.
11. **Acceptance:** Baselines are distinct; split leakage is checked; no KB facts from unapproved state; no improvement claim without measurements and uncertainty.
12. **Definition of Done:** Evaluator runs deterministically on fixtures and reports unavailable runtime measurements.
13. **Out of scope:** Training/fine-tuning, real-book processing, changing model/context policy.
14. **Final report:** measures, splits, baseline results or blockers.

### FE-05 — Integrate Knowledge Base Workspace

1. **Objective:** Integrate all isolated KB panels into the reader mount point and connect selected book/chapter.
2. **Context:** Panels and legacy reader are separate; keep translation and manual context flow intact.
3. **Dependencies:** FE-02, FE-03, FE-04, TR-01.
4. **Branch/merge:** `feature/fe-05-kb-workspace-integration`; base and target are the user-selected root integration branch; merge only after #3 dependencies and FE-00's handoff; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `frontend/src/features/kb/KnowledgeBaseWorkspace.jsx`.
6. **Read-only files:** `App.jsx`, FE panels/client, G02, TR-01 API.
7. **Forbidden files:** App shell, feature panels, package manifests, backend, `.env`, data/source text.
8. **Implementation:** Compose panels, pass book/chapter identity, keep review/loading/error/empty states separate, connect context preview to selected chapter. Do not duplicate network logic.
9. **Contract references:** G02, AC-CTX-05, AC-API-04.
10. **Tests/commands:** From `frontend/`: `npm run build`.
11. **Acceptance:** Build passes; preview uses selected chapter; existing reader/manual notes/stream/cancel remain accessible; no UI-side approval inference.
12. **Definition of Done:** Workspace composes panels without touching hot `App.jsx`.
13. **Out of scope:** New endpoints or changes to panel internals.
14. **Final report:** integration behavior and build result.

### EXT-02 — Extraction Proposal API and Persistence

1. **Objective:** Connect the approved extraction adapter to the approved product trigger and persist validated output as reviewable proposals.
2. **Context:** The approved architecture requires extraction but does not yet freeze an invocation endpoint/flow. G02 must obtain the user's decision; never invent a route or trigger.
3. **Dependencies:** KB-01, KB-02, EXT-01, and explicit G02 approval of extraction invocation, request/response, authorization and persistence semantics. Otherwise remain BLOCKED.
4. **Branch/merge:** `feature/ext-02-extraction-workflow`; base and target are the user-selected root integration branch; merge only after #3 dependencies and KB-01's `main.py` handoff; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/app/api/kb_extraction.py`, `backend/app/main.py`, `backend/tests/test_kb_extraction_api.py`.
6. **Read-only files:** G02, extraction adapter/service, KB repository/schemas, KB router and fake fixtures.
7. **Forbidden files:** `database.py`, `api/kb.py`, `api/books.py`, translation/provider files, frontend, `.env`, data/source content.
8. **Implementation:** Implement only the user-approved trigger flow; validate book/chapter scope; persist validated results as `proposed`; retain evidence and provenance; return reviewable proposal IDs. Failed/invalid extraction must not partially persist or auto-approve.
9. **Contract references:** G02, KB-01, KB-02 and EXT-01.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_kb_extraction_api.py`.
11. **Acceptance:** Fake adapter tests cover successful proposal creation, invalid output, provider error, atomic persistence, evidence linkage, and proposed-only state. No live model needed for tests.
12. **Definition of Done:** Contract-approved flow and tests pass; no provider/model assumptions.
13. **Out of scope:** Designing the trigger, changing provider strategy, review UI, translation integration.
14. **Final report:** approved invocation contract, persisted proposal behavior, tests, remaining runtime limits.

### QA-01 — Cross-Module Regression and Fake-LLM Tests

1. **Objective:** Add focused integration tests proving the approved-only context pipeline and existing translation compatibility end to end in-process.
2. **Context:** No real book text or external service. Use temp SQLite and fake provider only.
3. **Dependencies:** KB-01, CTX-01, TR-01, FE-05.
4. **Branch/merge:** `feature/qa-01-mvp-regression`; base and target are the user-selected root integration branch; merge only after #3 dependencies; post-merge checks are #10; commit only if explicitly requested, no push.
5. **Owned files:** `backend/tests/test_mvp_integration.py`.
6. **Read-only files:** all application modules, existing tests, contracts and synthetic fixtures.
7. **Forbidden files:** production code, frontend, database/data, `.env`, provider runtime, actual Ollama.
8. **Implementation:** Exercise create/propose/reject/approve → retrieval → preview/translation using synthetic records and fake LLM; include cross-book, out-of-range, reverse-direction, empty-KB, manual-notes, cancellation and completed-save cases.
9. **Contract references:** G01/G02/G03, acceptance AC-KB/AC-API/AC-CTX/AC-TR.
10. **Tests/commands:** From `backend/`: `uv run pytest -q tests/test_mvp_integration.py tests/test_translation.py tests/test_chapters.py`; from `frontend/`: `npm run build`.
11. **Acceptance:** Proposed/rejected never reach fake provider; only valid approved direction does; cancellation stores no partial; existing contracts still pass; frontend build passes.
12. **Definition of Done:** Both targeted backend tests and frontend build pass.
13. **Out of scope:** Fixing unrelated failures, real Ollama benchmark, changing app code.
14. **Final report:** test commands/results, contract coverage, remaining defects.

## 7. P2 extension items

Keep schema/service seams open, but do not schedule implementation in MVP:

- Relationship graph visualization.
- Advanced confidence calibration.
- Automatic speaker attribution.
- Advanced entity resolution/character merge.
- Complex relationship inference.

No P2 task may weaken the directed-edge, explicit review, evidence, validity or approved-only guarantees.
