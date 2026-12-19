# NovelTrans MVP Acceptance Criteria

Tài liệu này xác định tiêu chí nghiệm thu kiến trúc MVP. Mọi mục performance còn thiếu benchmark đều ghi rõ trạng thái.

## A. Knowledge Base data

### AC-KB-01 Character

- Character có stable ID, book ID, canonical name, optional description, management status và timestamps.
- Tên không là key duy nhất.
- Hai character cùng tên không bị tự động merge.
- Invalid/blank canonical name không được lưu.

### AC-KB-02 Alias

- Alias liên kết đúng character trong đúng book.
- Alias có type, optional validity range, evidence và review state.
- `valid_to < valid_from` bị reject.
- Một alias không được coi approved nếu chỉ ở proposed/rejected.

### AC-KB-03 Directed relationship

- Relationship lưu source và target theo hướng rõ.
- Source không bằng target.
- Relationship có validity range, evidence, review state.
- `A -> B` không tự suy ra `B -> A`.
- Conflicting approved proposals được hiển thị hoặc resolved theo quy tắc documented.

### AC-KB-04 Addressing

- Addressing là hai record hướng hoặc equivalent independent representation.
- Có riêng speaker self form và speaker addressee form.
- `B -> A` không suy ra từ `A -> B`.
- null/unknown không được thay bằng pronoun mặc định.
- Record có validity range, evidence và review state.

### AC-KB-05 Evidence

- Evidence gắn book và chapter.
- Có assertion type và assertion ID.
- Có excerpt hoặc source position.
- Invalid offsets bị reject.
- Evidence không chứa dữ liệu truyện thật trong tài liệu planning.
- Evidence retrieval xác định được source và source creator.

### AC-KB-06 Review

- Chỉ có proposed/approved/rejected là tối thiểu.
- Không auto-approve.
- Owner local MVP có quyền approve/reject.
- Proposed có thể sửa trước review.
- Rejected loại khỏi retrieval.
- Approved có thể thay thế bằng proposal mới.
- Replacement không xóa history.
- Review response có review state và reviewed metadata.

## B. Knowledge Base API

### AC-API-01 Book scoping

- Tất cả character/entity query thuộc đúng book.
- Cross-book character/relationship/addressing bị reject.
- Unknown book/character/chapter trả 404.

### AC-API-02 Validation

- Request schema chặn blank required text.
- Chapter number >0.
- Relationship source/target khác nhau.
- Addressing speaker/addressee khác nhau.
- Validity range hợp lệ.
- Evidence offset hợp lệ.
- Invalid payload trả 422 hoặc detail contract tương đương.

### AC-API-03 Transitions

- proposed->approved/rejected hợp lệ.
- Invalid repeated transition trả 409.
- Rejected không tự open lại.
- Direct modification của approved entity không silently làm thay đổi approved fact; implementation phải có proposal/replacement lifecycle.

### AC-API-04 Compatibility

- Existing books/chapter/context/translation endpoints không đổi request/response shape khi không mở rộng bắt buộc.
- Existing `/chapters` compatibility endpoint còn hoạt động.
- SSE event vẫn gồm delta/completed/error.
- Cancel không lưu partial text.

## C. Context retrieval

### AC-CTX-01 Approved only

- Retrieval không trả proposed hoặc rejected fact.
- Manual notes không được xem là approved evidence.
- Không truy vấn entity missing review state trong approved-only query.

### AC-CTX-02 Book and chapter validity

- Entity phải thuộc đúng book.
- Entity có hiệu lực tại chapter_number hiện tại.
- Future fact không được đưa vào context.
- Ended fact không được đưa vào context sau valid_to.

### AC-CTX-03 Direction and addressing

- Relationship giữ đúng source→target.
- Addressing giữ đúng speaker/addressee.
- Reverse hướng không được suy ra.
- Unknown form không được tạo mặc định.

### AC-CTX-04 Empty KB

- KB trống vẫn dịch bằng source text và manual notes.
- Không trả approved fact giả.
- Không bắt buộc evidence để translation chạy.

### AC-CTX-05 Context preview

- Preview trả combined context, KB context, manual notes và conflict state.
- Preview không gọi Ollama.
- Preview không lưu translation.

### AC-CTX-06 Context budget

- Context Builder có `token_budget` hoặc equivalent.
- Không fixed chunk size được tuyên bố đã benchmark.
- Output đặt priority: identity/aliases, relationship, addressing, manual notes.
- Truncation không làm biến approved fact thành relationship/addressing ngược.
- CHƯA XÁC MINH: tokenizer chính xác và chunk size.

### AC-CTX-07 Conflict handling

- Approved facts conflict được identify hoặc deterministically resolve theo quy tắc đã documented.
- Conflict resolution không dùng uncalibrated confidence để approved.
- UI hoặc preview nêu conflict thay vì tự chọn ngầm.

## D. Translation compatibility

### AC-TR-01 Existing API

- Sync translation endpoint giữ behavior existing.
- Stream translation endpoint giữ SSE protocol.
- Completed stream lưu translation, model ID, prompt version và metrics khi có.
- Partial stream không lưu hoàn chỉnh.

### AC-TR-02 Cancellation

- User abort trên frontend đóng SSE/browser request.
- Backend closes provider stream trong finally/connection cancellation.
- Không lưu partial text.
- Cancelled state không bị mistaken thành completed.

### AC-TR-03 Ollama

- Ollama provider chỉ được gọi từ backend.
- Source text không gửi ra third-party.
- Model config hiện giữ num_ctx source 8192.
- CHƯA XÁC MINH: generation thành công, effective num_ctx và model throughput.
- CHƯA XÁC MINH: Ollama 400 on structured JSON request; không coi structured output đã support.

### AC-TR-04 Prompt

- Prompt có Book ID và chapter number.
- Prompt tách source text khỏi approved KB context.
- Manual notes vẫn được thêm vào prompt.
- Prompt không yêu cầu model tự tạo relationship/addressing fact không evidence.

## E. Evaluation

### AC-EVAL-01 Extraction metrics

- Precision, recall, F1 được lưu cho character/alias extraction.
- Metric không tính rejected/proposed như approved ground truth.

### AC-EVAL-02 Relationship metrics

- Directed relation accuracy được đo theo source/target/type.
- Evidence correctness được ghi riêng.

### AC-EVAL-03 Addressing metrics

- Self-reference accuracy.
- Addressee-form accuracy.
- Honorific error rate.
- Reverse direction được coi đúng nếu predicted đúng two separate records.

### AC-EVAL-04 Human review

- Acceptance, rejection và missing-evidence rate được ghi.
- Review time được đo nếu feature thực hiện.
- Không kết luận human reviewer agreement khi chưa có annotation.

### AC-EVAL-05 Split and leakage

- Train/dev/test không chia evidence và assertion của cùng chapter range.
- Baseline zero-shot có.
- Baseline manual notes có.
- Baseline approved KB có.
- Baseline approved KB + manual notes có.

### AC-EVAL-06 Translation consistency

- Name, relationship và addressing consistency được đo trên held-out chapters.
- Không báo cải thiện phần trăm trước measurement.
- Test compare at least zero-shot, manual, KB, KB+manual.

## F. Safety

### AC-SAFE-01 Data boundary

- Không đọc `.env` values.
- Không đọc `data/` hoặc truyện.
- Không gửi source text ra third-party.
- Không ghi real novel text trong planning documents.
- Mock JSON chỉ dùng synthetic text.

### AC-SAFE-02 Design-only scope

- Task này không sửa code/application.
- Không sửa SQLite schema.
- Không cài dependency/model/config.
- Không thực hiện Git migration.
- Không commit/stage/push.

### AC-SAFE-03 Unverified items

- Cấu hình máy: i7-12700H hoặc i7-12500H được ghi rõ; không tự kết luận.
- Runtime DB override: CHƯA XÁC MINH.
- Ollama generation: CHƯA XÁC MINH.
- Token limit/chunk size: CHƯA XÁC MINH.
- Real-world performance target: CHƯA XÁC MINH.

## G. Git and repository

### AC-GIT-01 Migration plan

- Plan protects existing backend `.git` and untracked state.
- Plan identifies nested `.git` risk.
- Plan includes pre/post `git status`.
- Plan includes rollback.
- Plan keeps `.env`, `data/`, model files outside migration scope.
- No actual migration in architecture task.

### AC-GIT-02 Monorepo confirmation

- Sau khi separate migration task thực hiện, one root mới phải manage backend/frontend/docs.
- Backend status, frontend and docs are visible in same root.
- Node dependencies/cache, `.venv`, `.env`, database and source data are ignored theo policy.

## H. Backlog traceability

This section maps the approved acceptance criteria to implementation tasks. It does not relax or replace any criterion above. IDs refer to `TASK_BACKLOG.md`.

| Criteria | Owning implementation task(s) |
|---|---|
| AC-KB-01 Character | DB-01, DB-02, DB-03, KB-01, FE-02, QA-01 |
| AC-KB-02 Alias | DB-01, DB-02, DB-03, KB-01, FE-02, QA-01 |
| AC-KB-03 Directed relationship | DB-01, DB-02, DB-03, KB-01, FE-03, CTX-01, QA-01 |
| AC-KB-04 Addressing | DB-01, DB-02, DB-03, KB-01, FE-03, CTX-01, QA-01 |
| AC-KB-05 Evidence | DB-01, DB-02, DB-03, KB-01, KB-02, FE-04, QA-01 |
| AC-KB-06 Review | DB-02, KB-01, FE-02, FE-03, QA-01 |
| AC-API-01..04 | G02, DB-03, KB-01, TR-01, FE-01, FE-05, EXT-02, QA-01 |
| AC-CTX-01..04 | CTX-01, CTX-02, TR-01, QA-01 |
| AC-CTX-05..07 | CTX-02, TR-01, FE-04, FE-05, QA-01 |
| AC-TR-01..04 | TR-01, QA-01 |
| AC-EVAL-01..04 | EV-01, EV-02 |
| AC-EVAL-05..06 | EV-01, EV-03 |
| AC-SAFE-01 | All data/evaluation tasks, especially G03, EV-01, BM-01, EV-03, QA-01 |
| AC-SAFE-02 | Applies to the Task 02B planning work only; implementation tasks in `TASK_BACKLOG.md` are explicitly scoped to make code changes |
| AC-SAFE-03 | DB-01, BM-01, CTX-02, EXT-01; unresolved runtime/hardware facts remain marked unverified |
| AC-GIT-01..02 | G00 |

### Backlog blockers do not change acceptance

- G01/G02 remain blocked until the user resolves the choices listed in `TASK_BACKLOG.md`; no implementation Agent may fill them by inference.
- EXT-01 remains blocked until extraction output strategy is approved. KB-02 validation against injected/fake output does not claim successful Ollama extraction.
- CTX-02 remains blocked until context ordering, conflict, token-budget and truncation policy are approved and BM-01 evidence is available.
- BM-01 may report measurements but may not change model/configuration or choose production chunk size without separate user approval.
