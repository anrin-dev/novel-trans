# Architecture Decisions

## 1. Đã chốt

### AD-01 Hai module MVP

- Character & Relationship Knowledge Base.
- Context-aware English-to-Vietnamese Translation.

### AD-02 Approved-only retrieval

- Translation retrieval chỉ sử dụng `approved`.
- `proposed` và `rejected` không được gửi cho Ollama.
- Manual notes không được nâng thành approved evidence.

### AD-03 Directed relationship

- Relationship là directed edge `source -> target`.
- Không đối xứng.
- Không suy ra reverse edge.

### AD-04 Independent addressing

- A→B và B→A là hai bản ghi.
- Speaker self form và addressee form là hai trường riêng.
- Unknown là null/unknown, không mặc định pronoun.

### AD-05 Evidence and review

- Evidence gắn assertion và chapter.
- Review tối thiểu proposed/approved/rejected.
- Không auto-approval.
- Owner local app là reviewer MVP.

### AD-06 Preserve manual notes

- `context_notes` và PATCH context API giữ nguyên nghĩa hiện tại.
- KB bổ sung context thay vì thay API/manual flow ngay trong MVP.

### AD-07 Preserve existing translation API and SSE

- Sync and stream routes remain.
- SSE events remain delta/completed/error.
- Cancellation closes stream and completed-only persistence remains.

### AD-08 Monorepo only as plan

- Monorepo root đích là `novel-trans/`.
- Task architecture không thực hiện Git migration.
- Không commit, stage, push hoặc xóa `.git`.

## 2. Đề xuất chưa chốt

### AD-P01 Chapter identifier in APIs

Đề xuất dùng `chapter_number` trong public KB validity contract. Cần backend/frontend xác nhận nếu phải dùng stable `chapter_id`.

### AD-P02 Character stable ID format

Đề xuất stable ID do backend sinh. SQLite có thể dùng integer hoặc UUID text. Không chốt format đến khi schema implementation được lên kế hoạch.

### AD-P03 Relationship replacement

Đề xuất tạo bản ghi proposal mới thay vì mutate approved record. Cần chốt cách lưu old/new, `superseded_by`, và valid_to.

### AD-P04 Conflict resolution

Đề xuất ưu tiên range cụ thể, nhưng chưa chốt deterministic rule cho approved conflicts cùng range.

### AD-P05 Context priority

Identity/alias -> relationship -> addressing -> manual notes. Đây là proposed order; benchmark có thể thay đổi.

### AD-P06 Context token budget

Đề xuất dynamic budget cho phần approved KB. Chunk size chưa chốt.

### AD-P07 Character/alias evidence minimum

Manual tạo alias có thể không evidence, nhưng extraction proposal bắt buộc evidence. Cần user xác nhận exact rule.

### AD-P08 Local owner authorization

MVP không xác nhận authentication/role. Owner quyền approve/reject là đề xuất cho local app.

### AD-P09 Conflicting manual notes

Manual notes chưa có precedence rule với approved KB. Đề xuất approved KB đứng trước manual notes trong prompt, nhưng cần xác nhận.

## 3. Trade-offs

### T-01 Strict approved-only

- Ưu: deterministic và tránh đưa unreviewed fact vào translation.
- Chi phí: context có thể nghèo nếu chưa đủ review.
- Bù: KB trống vẫn dịch được bằng source/manual notes.

### T-02 Separate addressing records

- Ưu: đúng speaker/addressee, không suy diễn reverse.
- Chi phí: nhiều record và UI phức tạp hơn.
- Bù: không dùng complex graph abstraction trong MVP.

### T-03 SQLite relational model

- Ưu: phù hợp local MVP, atomic review state, evidence join.
- Chi phí: migration later cần schema kế hoạch rõ.
- Bù: không cần thêm database engine.

### T-04 Prompt context text, not graph

- Ưu: dễ tích hợp Ollama hiện có.
- Chi phí: không có ranking/graph reasoning phức tạp.
- Bù: chỉ context approved/range-filtered cần thiết.

### T-05 Integer vs UUID

- Integer đơn giản với SQLite.
- UUID giúp stable across migration/import.
- Trade-off đến khi implementation chọn migration/import requirements.

### T-06 Confidence metadata

- Confidence hỗ trợ ranking/audit.
- Không dùng để auto approve.
- Uncalibrated confidence không tăng trust.

## 4. Rủi ro xung đột giữa Agent

### R-01 Shared files

`frontend/src/App.jsx`, `backend/app/api/books.py`, `backend/app/db/database.py`, `backend/app/services/translation.py` là hot spots. Các Agent implementation sau này nên phân task theo contract.

### R-02 No schema applied

Documented tables may conflict with existing `book_chapters`; implementation Agent phải migration plan riêng.

### R-03 API naming

Contract không bị khóa bởi route naming; nếu implementation prefers `/kb/...`, phải mở rộng existing router nhất quán thay vì duplicate.

### R-04 Evidence storage

Excerpt or offset can duplicate. Implementation phải pick policy để không drift.

### R-05 Addressing unknown

Không map unknown thành fallback pronoun. Agent không được dùng manual default.

### R-06 Review state scope

Character, alias, relationship, addressing đều có review state. Implementation không được share one global review status across entity types if it loses granularity.

## 5. Câu hỏi chờ người dùng quyết định

1. Máy mục tiêu chuẩn là i7-12700H hay i7-12500H?
2. Nên dùng `chapter_id` hay `chapter_number` làm validity key public?
3. Approved relationship replacement có giữ old record và deprecate bằng range hay tạo superseded state?
4. Có cần role/multi-user trước MVP hay local owner đủ?
5. Order ưu tiên manual notes vs approved KB có phải như đề xuất?
6. Chunk size/token budget sẽ được chọn sau benchmark ở đâu?
7. Chấp nhận evidence excerpt trong database hay chỉ offset?
8. Monorepo root migration khi nào và ai thực hiện?
9. Có cho phép approved facts conflict; cách UI resolve conflict là gì?
10. Trạng thái character `merged/inactive` có triển khai trong MVP không?

## 6. CHƯA XÁC MINH

- DB runtime nếu có `DATABASE_PATH` override.
- Ollama generation thành công.
- Ollama effective num_ctx.
- GPU offload thực tế.
- Token throughput/latency/VRAM/RAM benchmark.
- Chunk size phù hợp.
- Structured JSON support.
- Browser cancellation end-to-end qua Ollama thật.
- Multi-user/auth behavior.
