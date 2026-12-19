# NovelTrans MVP Architecture

Tài liệu này là hợp đồng thiết kế cho MVP. Nó không thay đổi code, schema hoặc database.

## 1. Phạm vi

MVP gồm hai module:

1. Character & Relationship Knowledge Base.
2. Context-aware English-to-Vietnamese Translation.

Các quyết định đã chốt được ghi ở `ARCHITECTURE_DECISIONS.md`. Các mục được ghi **CHƯA XÁC MINH** không được các Agent coi là giả định đã triển khai.

## 2. Kiến trúc tổng thể

```mermaid
flowchart LR
    FE[React Frontend] --> API[FastAPI Application]
    API --> BOOKS[Book and Chapter API]
    API --> KB[Knowledge Base API]
    API --> CTX[Context Builder]
    BOOKS --> DB[(SQLite)]
    KB --> DB
    CTX --> DB
    CTX --> TS[TranslationService]
    TS --> OP[Ollama Provider]
    OP --> OL[Ollama]
    TS --> API
    API --> FE
```

```mermaid
flowchart TD
    S[Source chapter] --> M[Chapter metadata]
    M --> R[Retrieve approved KB facts]
    R --> V[Filter valid_from / valid_to]
    V --> C[Build bounded context]
    C --> T[TranslationService]
    T --> O[Ollama streaming]
    O --> D[Completed delta and metrics]
    D --> SAVE[Save only completed translation]
```

### Nguyên tắc phân lớp

- Route/API không truy vấn evidence dựa vào review state không chắc chắn.
- Knowledge Base service chịu trách nhiệm lọc `approved` và hiệu lực chương.
- Context Builder chịu trách nhiệm ưu tiên, loại bỏ xung đột và giới hạn ngân sách.
- TranslationService tiếp tục nhận manual notes và không phụ thuộc bắt buộc vào KB.
- Ollama adapter chịu trách nhiệm transport và streaming; không chứa quy tắc review.
- Frontend chỉ render contract và không suy luận dữ liệu KB đã duyệt hay chưa duyệt.

## 3. Dữ liệu hiện có cần bảo toàn

Các thực thể hiện có:

- `books`
- `chapters`
- `book_chapters`

Luồng dịch, SSE `delta/completed/error`, cancellation và lưu trạng thái translation hoàn chỉnh phải được giữ nguyên.

`book_chapters.context_notes` tiếp tục là manual notes theo chương. Bước MVP mới không thay đổi nghĩa trường này. Có thể xem nó là nguồn ưu tiên thấp hơn identity và các fact KB đã approved, nhưng thứ tự cụ thể vẫn là quyết định đề xuất.

### Mâu thuẫn đã xác minh

- File SQLite mặc định đã xác minh có ba bảng, nhưng thiếu năm cột metrics trong PRAGMA hiện tại.
- Initializer hiện có các cột metrics và sẽ thêm chúng bằng `ALTER TABLE` khi chạy.
- Không xác minh DB runtime nếu `DATABASE_PATH` bị override.
- 27 test đã pass là fake provider/route tests; chưa có generation Ollama thành công end-to-end.
- Ollama payload hiện không có `format`; một request schema thử nhận 400 và chưa xác minh structured output.
- Máy quan sát là i7-12700H, khác i7-12500H trong brief. Không xác nhận hiệu năng.

## 4. Data model đề xuất

`id` là stable identifier do backend sinh. Đề xuất dùng integer/UUID string tùy mapping SQLite. Không dùng tên nhân vật làm key.

Các trường audit như `created_at`, `updated_at`, `created_by`, `reviewed_by`, `reviewed_at` được thêm vào mọi entity khi triển khai. `created_by` nhận `"manual"`, `"heuristic"`, `"llm_extraction"` hoặc `"system"`; không khóa cứng chỉ một phương thức trong enum nếu sản phẩm sau này bổ sung nguồn mới.

### 4.1 Character

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `id` | stable ID | unique |
| `book_id` | FK | required |
| `canonical_name` | string | required, trim, 1-300 |
| `description` | string/null | optional |
| `management_status` | enum | `active`, `merged`, `inactive`; proposed character dùng review status riêng |
| `review_status` | enum | `proposed`, `approved`, `rejected` |
| `created_at` | datetime | system |
| `updated_at` | datetime | system |

Hai nhân vật có canonical name giống nhau vẫn là hai bản ghi riêng cho tới khi người dùng tạo relationship hoặc replacement rõ ràng. Không merge tự động.

### 4.2 Character alias

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `id` | stable ID | unique |
| `character_id` | FK | required |
| `alias` | string | required, trim |
| `alias_type` | enum/string | `nickname`, `alternate_name`, `title`, `honorific`, `other` |
| `valid_from` | chapter reference/null | optional |
| `valid_to` | chapter reference/null | optional |
| `evidence_refs` | evidence IDs | may be empty for manually entered facts |
| `review_status` | enum | proposed/approved/rejected |

Alias có thể là nullable evidence nhưng đề xuất extraction nên đính kèm ít nhất một evidence. Evidence thiếu không làm tự động approved.

### 4.3 Directed relationship

```text
source_character_id -> target_character_id
```

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `id` | stable ID | unique |
| `book_id` | FK | required |
| `source_character_id` | FK | required |
| `target_character_id` | FK | required, not equal source |
| `relation_type` | string | required |
| `description` | string/null | optional |
| `valid_from` | chapter reference | required hoặc explicit unknown |
| `valid_to` | chapter reference/null | null = no known end |
| `review_status` | enum | proposed/approved/rejected |
| `evidence_refs` | evidence IDs | recommended; required for extraction proposals |
| `confidence` | number/null | 0-1 if supplied |

Hướng không đối xứng: `A -> B` không suy ra `B -> A`. `valid_to < valid_from` invalid. Các bản ghi mâu thuẫn được lưu đồng thời khi ở trạng thái review; retrieval chỉ chọn approved facts ở chapter đang dịch.

`confidence` là metadata không hiệu chỉnh. MVP không dùng nó để approved tự động.

### 4.4 Addressing / honorific

Mô hình hai chiều, mỗi hướng là một bản ghi:

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `id` | stable ID | unique |
| `book_id` | FK | required |
| `speaker_id` | FK | required |
| `addressee_id` | FK | required, not equal speaker |
| `speaker_self_form` | string/null | form speaker dùng để tự xưng |
| `speaker_addressee_form` | string/null | form speaker dùng gọi addressee |
| `valid_from` | chapter reference | required hoặc explicit unknown |
| `valid_to` | chapter reference/null | null = no known end |
| `review_status` | enum | proposed/approved/rejected |
| `evidence_refs` | evidence IDs | recommended; required for extraction proposals |

Không gộp hai chiều thành một trường pair. `B -> A` là bản ghi riêng. Giá trị unknown biểu diễn bằng `null`, không tự điền `"tôi"`, `"bạn"`, `"ngài"` hay tên mặc định. `speaker_self_form` và `speaker_addressee_form` có thể khác nhau độc lập.

Ví dụ fake:

```json
{
  "speaker_id": "char-a",
  "addressee_id": "char-b",
  "speaker_self_form": "ta",
  "speaker_addressee_form": "ngài",
  "valid_from": {"chapter_number": 3},
  "valid_to": null
}
```

### 4.5 Evidence

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| `id` | stable ID | unique |
| `book_id` | FK | required |
| `chapter_id` | FK | required |
| `excerpt` | string/null | optional; không bắt buộc lưu toàn bộ |
| `source_start_offset` | integer/null | optional, >=0 |
| `source_end_offset` | integer/null | optional, >= start |
| `assertion_type` | enum | `character_alias`, `directed_relationship`, `addressing`, `character_identity` |
| `assertion_id` | stable ID | ID entity được evidence hỗ trợ |
| `source_type` | enum | `manual`, `extraction_model`, `rule`, `import` |
| `created_by` | stable ID/string | required |
| `created_at` | datetime | system |

Evidence không chứa dữ liệu truyện thật trong tài liệu. Ứng dụng lưu excerpt hoặc offset tùy thiết kế. Một evidence có thể hỗ trợ nhiều assertion nếu mapping được implementation hóa rõ; MVP có thể dùng join riêng `assertion_evidence`.

### 4.6 Review workflow

Trạng thái hợp lệ:

- `proposed`
- `approved`
- `rejected`

Người tạo đề xuất:

- Hệ thống extraction hoặc user khi thêm thủ công.
- Trong MVP, người dùng sở hữu workspace/local app có quyền approve/reject.
- Không xác định auth role multi-user vì chưa có yêu cầu: role dành cho local owner là quyết định CHƯA XÁC MINH.

Chuyển trạng thái:

```text
proposed -> approved
proposed -> rejected
approved -> tạo replacement proposal -> approved replacement
rejected -> không tự động được gọi lại
```

Quy tắc:

- Không có auto-approval.
- Từ `proposed`, owner có thể sửa các trường trước khi approve/reject.
- Sửa chỉ có nghĩa đổi nội dung proposal; chỉnh sửa không tạo lịch sử mất evidence.
- Từ chối giữ bản ghi `rejected` để audit và loại khỏi retrieval.
- Approved có thể bị thay thế bởi một proposal mới. Proposal mới có cùng semantic target nhưng tạo bản ghi mới; bản approved cũ giữ nguyên history và có thể đặt `valid_to` hoặc relationship deprecation theo implementation.
- Nếu không có cơ chế version ở entity MVP, backend phải lưu `superseded_by` thay thế như trường optional.
- Một fact có hiệu lực mới không ẩn fact cũ nếu hai chapter range hợp lệ khác nhau.
- Translation retrieval loại bỏ tất cả `proposed` và `rejected`.

## 5. Chapter validity

Đại diện vị trí hiệu lực:

```json
{"chapter_id": "chapter-..."}
```

Hoặc, để API không phụ thuộc vào database internals:

```json
{"chapter_number": 3}
```

Chapter range được hiểu nội bộ theo `chapter_number` trong cùng `book_id`. Đề xuất chốt contract phía API dùng `chapter_number`.

Fact hợp lệ tại chương `n` khi:

```text
valid_from.chapter_number <= n
và (valid_to is null hoặc n <= valid_to.chapter_number)
```

`valid_from=null` vẫn chưa xác định effective range; không dùng cho automatic retrieval trừ owner explicitly đặt `valid_from_chapter=null` với nghĩa "toàn bộ sách". Nếu hỗ trợ nghĩa đó, API phải có thêm enum `validity_scope = "unknown" | "book_start" | "chapter_range"`.

## 6. Context Builder

Thứ tự đề xuất:

1. Character identity và alias.
2. Approved directed relationship.
3. Approved addressing/honorific.
4. Manual notes.
5. Ghi chú/metadata khác.

Thứ tự này là đề xuất kiến trúc, chưa chốt bằng benchmark.

### Nguyên tắc retrieval

- Chỉ truy vấn record `review_status = approved`.
- Chỉ lấy record thuộc đúng `book_id`.
- Chỉ lấy relationship theo hướng source→target.
- Chỉ lấy addressing với `speaker_id` và `addressee_id` đúng hướng.
- Filter theo chapter number.
- Không suy ra relationship/reverse addressing/unknown self form.
- Không infer nhân vật merged chỉ vì alias trùng.
- Khi KB trống, context chỉ chứa manual notes và source text vẫn dịch được.
- Manual notes không thể cấp approved evidence cho KB; nó chỉ là prompt context hiện có.

### Xung đột

Khi approved facts mâu thuẫn:

1. Ưu tiên fact có range chapter cụ thể hơn; ví dụ valid_from=12 được ưu tiên hơn fact "toàn bộ sách".
2. Nếu cùng range và có cùng semantic key, đánh dấu conflict thay vì tự chọn.
3. Context gửi cảnh báo ngắn cho model; ví dụ không ép model chọn tên.
4. Các nhà cung cấp có thể dùng deterministic newest-approved rule sau bài benchmark; chưa chốt trong MVP.

### Token budget

Context Builder nhận `token_budget` do service cấu hình. Không chọn chunk size cố định:

- Source context gồm source text và approved KB context.
- `num_ctx=8192` là source hiện có; không xác minh đây là runtime effective context.
- Chunk size chưa được benchmark.
- Token budget phải được tính sau khi biết provider metadata thực tế.
- Output tối thiểu bảo toàn identity; rồi alias; relationship; addressing; manual notes; theo thứ tự truncation.

Trường hợp token estimator không có data chính xác: giới hạn dựa trên character estimate CHƯA XÁC MINH, không tuyên bố là token count. Implementation nên ghi rõ estimator hoặc use provider tokenizer khi có.

## 7. API contract

Tất cả response lỗi dùng:

```json
{
  "detail": "Human-readable message",
  "code": "OPTIONAL_MACHINE_CODE"
}
```

Validation theo Pydantic-equivalent ở backend.

### 7.1 API hiện giữ nguyên

| Method | Path | Trạng thái |
|---|---|---|
| POST | `/books` | giữ nguyên |
| GET | `/books` | giữ nguyên |
| POST | `/books/{book_id}/chapters` | giữ nguyên |
| GET | `/books/{book_id}/chapters` | giữ nguyên |
| PATCH | `/books/{book_id}/chapters/{chapter_id}/context` | giữ nguyên; chỉ cập nhật manual notes |
| POST | `/chapters` | giữ nguyên compatibility |
| POST | `/books/{book_id}/chapters/{chapter_id}/translate` | giữ nguyên non-streaming |
| POST | `/books/{book_id}/chapters/{chapter_id}/translate/stream` | giữ nguyên streaming contract |
| GET | `/health` | giữ nguyên |

Translation route được mở rộng ngầm để inject approved KB; payload request và SSE không phá vỡ.

### 7.2 Character

#### List

`GET /books/{book_id}/characters?review_status=approved&search=...`

Query optional: `review_status`, `search`.

Response:

```json
[
  {
    "id": "char-a",
    "book_id": "book-1",
    "canonical_name": "An",
    "description": "Nhân vật giả lập",
    "management_status": "active",
    "review_status": "approved",
    "created_at": "2026-01-01T00:00:00Z",
    "updated_at": "2026-01-01T00:00:00Z"
  }
]
```

#### Detail

`GET /books/{book_id}/characters/{character_id}`

Response gồm Character và embedded counts hoặc lists optional. Không bắt buộc expansion mặc định.

#### Create

`POST /books/{book_id}/characters`

Request:

```json
{
  "canonical_name": "An",
  "description": "Nhân vật giả lập"
}
```

Validation: name trim 1-300, `book_id` exists. New character mặc định `review_status=proposed`, kể cả manual tạo. `201`.

Errors: `404` unknown book/character; `422` validation.

#### Update

`PATCH /books/{book_id}/characters/{character_id}`

Request chỉ field được sửa:

```json
{
  "canonical_name": "An Lâm",
  "description": "Tên gọi chính đã sửa"
}
```

Approved character update tạo replacement proposal, không biến approved record thành proposed bằng side effect. Chi tiết cụ thể replacement sẽ được implementation chốt.

### 7.3 Alias

`GET /books/{book_id}/characters/{character_id}/aliases?review_status=approved`

`POST /books/{book_id}/characters/{character_id}/aliases`

Request:

```json
{
  "alias": "Bé An",
  "alias_type": "nickname",
  "valid_from": {"chapter_number": 1},
  "valid_to": {"chapter_number": 5},
  "evidence": [{"chapter_id": "chapter-1", "excerpt": "..." }]
}
```

Nếu evidence excerpt là dữ liệu giả lập trong thiết kế. Backend không ghi source content thật trong docs.

Validation: alias trim, valid range, character thuộc book, evidence chapter thuộc book. Review state default proposed.

Review alias có thể reuse endpoint relationship/addressing review chung:

`POST /kb/aliases/{alias_id}/review`

Hoặc extension theo naming. MVP đề xuất shared action contract:

```json
{"action": "approve"}
```

hoặc `{"action":"reject","reason":"..."}`.

`200`; `409` invalid transition; `404` unknown; `422` invalid request.

### 7.4 Relationship

List:

`GET /books/{book_id}/relationships?chapter_number=12&review_status=approved&source_character_id=char-a`

Kết quả chỉ `approved` nếu query không có state. Thiết kế đề xuất không cho phép `review_status=rejected` qua public translation context.

Propose:

`POST /books/{book_id}/relationships`

```json
{
  "source_character_id": "char-a",
  "target_character_id": "char-b",
  "relation_type": "mentor",
  "description": "An is mentored by Bình.",
  "valid_from": {"chapter_number": 3},
  "valid_to": null,
  "confidence": 0.82,
  "evidence": [
    {
      "chapter_id": "chapter-3",
      "excerpt": "[đoạn giả lập]",
      "source_start_offset": 10,
      "source_end_offset": 35,
      "source_type": "extraction_model"
    }
  ]
}
```

Response `201` kèm `review_status=proposed`.

Review:

`POST /books/{book_id}/relationships/{relationship_id}/review`

```json
{"action":"approve","reason":null}
```

Hoặc:

```json
{"action":"reject","reason":"Contradictory evidence"}
```

Transitions:

- `proposed -> approved` hoặc `rejected`
- `approved ->` không direct reject; tạo replacement proposal hoặc deprecate.
- `rejected ->` không auto re-open.

Errors như trên.

### 7.5 Addressing

List:

`GET /books/{book_id}/addressing?speaker_id=char-a&addressee_id=char-b&chapter_number=12&review_status=approved`

Propose:

`POST /books/{book_id}/addressing`

```json
{
  "speaker_id": "char-a",
  "addressee_id": "char-b",
  "speaker_self_form": "ta",
  "speaker_addressee_form": "ngài",
  "valid_from": {"chapter_number": 3},
  "valid_to": null,
  "evidence": [
    {
      "chapter_id": "chapter-3",
      "excerpt": "[đoạn giả lập]",
      "source_type": "extraction_model"
    }
  ]
}
```

Review:

`POST /books/{book_id}/addressing/{addressing_id}/review`

Tương tự relationship.

### 7.6 Evidence

`GET /books/{book_id}/evidence/{evidence_id}`

Response position + assertion reference.

`GET /books/{book_id}/characters/{character_id}/evidence`

Hoặc:

`GET /evidence?assertion_type=relationship&assertion_id=rel-1`

Đề xuất dùng assertion query thay vì endpoint quá nhiều.

Validation:

- Evidence chapter thuộc cùng book.
- offset không âm.
- `source_end_offset >= source_start_offset`.
- `assertion_id` tồn tại và đúng `assertion_type`.
- `excerpt` và offset có thể cùng null, nhưng source location không được hoàn toàn unknown.

### 7.7 Knowledge Base retrieval

`GET /books/{book_id}/kb/chapters/{chapter_number}?include=characters,aliases,relationships,addressing`

Response:

```json
{
  "book_id": "book-1",
  "chapter_number": 3,
  "characters": [],
  "aliases": [],
  "relationships": [],
  "addressing": [],
  "conflicts": []
}
```

Endpoint này chỉ trả approved facts and evidence metadata. Không dùng confidence để approved.

### 7.8 Translation context preview

`GET /books/{book_id}/chapters/{chapter_id}/translation-context`

Hoặc POST nếu preview cần source text override. MVP đề xuất GET để không duplicate source.

Response:

```json
{
  "chapter_id": "chapter-3",
  "chapter_number": 3,
  "kb_context": "[approved-only bounded context]",
  "manual_notes": "",
  "prompt_context": "[combined bounded context]",
  "budget": {
    "token_estimator": "CHƯA XÁC MINH",
    "budget_limit": null,
    "truncated": false
  },
  "conflicts": []
}
```

Trong preview không gọi Ollama.

### 7.9 Permission

MVP local-first không xác nhận role-based authorization. Tất cả owner API action được local app gọi. Không suy diễn authentication. Nếu product sau này cần multi-user, review records cần `reviewed_by` và role checks mở rộng; không tạo permission abstraction ở MVP.

## 8. Data examples

### 8.1 Nhân vật

```json
{
  "id": "char-a",
  "book_id": "book-demo",
  "canonical_name": "An",
  "description": "Nhân vật giả lập",
  "management_status": "active",
  "review_status": "approved"
}
```

```json
{
  "id": "char-b",
  "book_id": "book-demo",
  "canonical_name": "Bình",
  "description": "Nhân vật giả lập thứ hai",
  "management_status": "active",
  "review_status": "approved"
}
```

### 8.2 Alias

```json
{
  "id": "alias-a",
  "character_id": "char-a",
  "alias": "Bé An",
  "alias_type": "nickname",
  "valid_from": {"chapter_number": 1},
  "valid_to": {"chapter_number": 5},
  "review_status": "approved"
}
```

### 8.3 Relationship A → B

```json
{
  "id": "rel-a-b",
  "book_id": "book-demo",
  "source_character_id": "char-a",
  "target_character_id": "char-b",
  "relation_type": "student_of",
  "description": "An xem Bình là người dẫn dắt.",
  "valid_from": {"chapter_number": 3},
  "valid_to": {"chapter_number": 8},
  "review_status": "approved",
  "confidence": 0.74
}
```

### 8.4 Hai hướng addressing

```json
{
  "id": "address-a-b",
  "speaker_id": "char-a",
  "addressee_id": "char-b",
  "speaker_self_form": "ta",
  "speaker_addressee_form": "ngài",
  "valid_from": {"chapter_number": 3},
  "valid_to": null,
  "review_status": "approved"
}
```

```json
{
  "id": "address-b-a",
  "speaker_id": "char-b",
  "addressee_id": "char-a",
  "speaker_self_form": "tôi",
  "speaker_addressee_form": "An",
  "valid_from": {"chapter_number": 6},
  "valid_to": null,
  "review_status": "approved"
}
```

Hai hướng có hai mốc hiệu lực khác nhau để minh họa thay đổi theo chapter.

### 8.5 Evidence

```json
{
  "id": "ev-demo-1",
  "book_id": "book-demo",
  "chapter_id": "chapter-3",
  "excerpt": "[Đoạn văn giả lập do Agent tạo để minh họa evidence]",
  "source_start_offset": 10,
  "source_end_offset": 48,
  "assertion_type": "directed_relationship",
  "assertion_id": "rel-a-b",
  "source_type": "extraction_model",
  "created_by": "demo-extractor",
  "created_at": "2026-01-01T00:00:00Z"
}
```

### 8.6 Proposal rejected

```json
{
  "id": "address-rejected-demo",
  "speaker_id": "char-b",
  "addressee_id": "char-a",
  "speaker_self_form": "bản thân",
  "speaker_addressee_form": "cậu",
  "valid_from": {"chapter_number": 3},
  "valid_to": null,
  "review_status": "rejected",
  "rejection_reason": "Không có evidence phù hợp"
}
```

### 8.7 Proposal approved

```json
{
  "id": "alias-approved-demo",
  "character_id": "char-a",
  "alias": "Bé An",
  "alias_type": "nickname",
  "valid_from": {"chapter_number": 1},
  "valid_to": {"chapter_number": 5},
  "review_status": "approved",
  "reviewed_at": "2026-01-02T00:00:00Z"
}
```

## 9. Evaluation architecture

Evaluation bắt đầu sớm và dùng dữ liệu giả lập hoặc dữ liệu đã được phép; không đưa truyện thật vào tài liệu.

### 9.1 Metrics

| Lĩnh vực | Metric |
|---|---|
| Extraction | Character/alias precision, recall, F1 |
| Relationship | Directed relation accuracy, evidence correctness |
| Addressing | Self-reference accuracy, addressee-form accuracy, honorific error rate |
| Human review | Acceptance, rejection, review time, missing-evidence rate |
| Translation | Tên riêng consistency, relationship consistency, addressing consistency |

### 9.2 Label format

JSONL, một assertion cho một line:

```json
{
  "evaluation_id": "eval-synthetic-001",
  "book_id": "demo",
  "chapter_number": 3,
  "assertion_type": "addressing",
  "expected": {
    "speaker_id": "char-a",
    "addressee_id": "char-b",
    "speaker_self_form": "ta",
    "speaker_addressee_form": "ngài"
  },
  "predicted": null,
  "evidence": [
    {
      "excerpt": "[đoạn giả lập]",
      "source_start_offset": 10,
      "source_end_offset": 48
    }
  ],
  "review_status": "approved"
}
```

Các annotation thực tế nên có schema riêng cho annotator ID và timestamp. Không ghi dữ liệu truyện thật ra tài liệu nếu không được phép.

### 9.3 Split

- Book-level hoặc chapter-range-level split để tránh leakage.
- Không chia chapter của cùng một book giữa train/dev/test nếu nó làm extractor nhìn thấy evidence.
- Human evaluation có thể dùng held-out chapter ranges.
- Label evidence và assertion cùng split.
- Nếu split theo book không đủ số lượng, dùng stratified chapter range; ghi rõ leak controls.

### 9.4 Baselines

1. Zero-shot không KB.
2. Manual notes hiện có.
3. Approved KB only.
4. Approved KB + manual notes.

Không báo cáo cải thiện phần trăm cho đến khi có kết quả đo có thể lặp lại.

### 9.5 Guidelines

- Gán từng assertion, không suy ra reverse relation.
- Label self-reference và addressee-form độc lập.
- Evidence chỉ được dùng nếu thực tế hỗ trợ assertion.
- Khi không có bằng chứng, label unknown thay vì tự điền.
- Hai annotator review mâu thuẫn bằng adjudication được ghi rõ.

## 10. Git monorepo migration plan

Đây chỉ là kế hoạch. Không thực hiện.

### Hiện trạng

- Git root duy nhất là `backend/`.
- Repository backend chưa có commit.
- Backend các mục untracked gồm `.gitignore`, `.python-version`, README, app, package-lock, pyproject, src, tests, uv.lock.
- Frontend và docs nằm ngoài backend Git root.
- Không được giả định root mới đã tồn tại.

### Bước đề xuất

1. Trước migration, ghi lại:
   - `git -C backend status --short --branch`
   - danh sách nested `.git` bằng công cụ tìm kiếm an toàn
   - top-level novel-trans và file trùng tên.
2. Bảo toàn workspace bằng snapshot ngoài Git theo policy người dùng, không dùng lệnh xóa hay migration trong step này.
3. Xác nhận không có nested `.git` ngoài backend trước khi chọn monorepo root.
4. Di chuyển chỉ metadata Git của backend: thiết kế cần review trước khi command thực hiện.
5. Sau root mới, chạy `git status --short --branch`.
6. Xác nhận bằng `git add -N` hoặc công cụ staging khác? Kế hoạch không stage hiện tại. Sau migration task riêng mới có thể stage theo quyết định.
7. Xác nhận root mới thấy backend, frontend và docs.

### Rollback

- Giữ snapshot `.git` backend và workspace trước thay đổi.
- Nếu migration lỗi, restore root old `.git`, không xóa file ứng dụng.
- Kiểm tra lại status backend ban đầu.
- Không commit hay force reset trong rollback.

### Rủi ro nested `.git`

- `frontend/node_modules` không nên được repository theo dõi.
- `.gitignore` root cần quyết định frontend dependencies, data và env.
- Không migrate `.env`, `data/` hoặc `.venv` theo task; migration plan chỉ xác định ignore rules.

## 11. Điểm mở rộng được giữ lại

Không triển khai:

- Relationship graph visualization.
- Confidence calibration.
- Speaker attribution tự động.
- Character merging nâng cao.
- Complex relationship inference.

Các model data để evidence, validity, review state, directional IDs cho phép bổ sung sau. Không tạo graph engine hay ML abstraction không cần trong MVP.
