# NovelTrans — Project audit hiện trạng

Audit chỉ đọc code và chạy các kiểm tra nêu trong A5; không mở `.env`, không đọc `data/` hoặc nội dung truyện, không cài package, đổi cấu hình, migration hay model. `.env` và `data/` chỉ được ghi nhận là tồn tại. Task 01 chưa có đường dẫn cụ thể trong yêu cầu.

## Tổng hợp theo hai module

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Module 1 — nhân vật, alias, quan hệ có hướng, cách xưng hô có cấu trúc | Chưa triển khai | DDL chỉ có `chapters`, `books`, `book_chapters`: `backend/app/db/database.py:30-71`; `kb.py` và `extraction.py` tồn tại nhưng rỗng (0 byte) |
| Module 1 — evidence trích văn bản và trạng thái duyệt đề xuất/xác nhận/từ chối | Chưa triển khai | Không có bảng/cột tương ứng trong DDL `backend/app/db/database.py:30-87`; chỉ có translation status `pending/completed/failed` |
| Module 1 — mốc chương hiệu lực cho quan hệ/cách gọi | Chưa triển khai | `chapter_number` chỉ định danh chương của bản ghi `book_chapters`: `backend/app/db/database.py:49-71` |
| Module 2 — dịch Anh–Việt, giữ sách/chương và bản dịch | Đã triển khai | `backend/app/api/books.py:31-224`; `backend/app/db/database.py:49-71` |
| Module 2 — streaming Ollama và hủy | Đã triển khai trong code | `backend/app/api/books.py:227-338`; `backend/app/services/translation_provider.py:219-333` |
| Module 2 — context từ KB đã duyệt | Chưa triển khai; hiện chỉ có ghi chú thủ công theo chương | `backend/app/services/context.py:1-12`; `backend/app/api/books.py:125-150` |
| Ollama config/prompt/JSONL parser | Đã triển khai | `backend/app/services/translation_provider.py:74-217`; `backend/app/services/translation.py:12-25` |
| Ollama structured JSON output ứng dụng | Chưa triển khai | Payload không có `format`: `backend/app/services/translation_provider.py:150-177` |
| Kiểm thử/lint/build hiện có | Đã chạy; pass | 27 tests, Ruff pass, frontend build pass; chi tiết `audit/A5-testing.md` |

## Không thể xác minh và cần gì

- **Schema SQLite đang dùng thực tế:** không mở `data/`; cần cho phép kiểm tra metadata/schema-only mà không đọc row hay text truyện.
- **Giá trị runtime lấy từ `.env`:** file tồn tại nhưng không đọc; cần cho phép xem các khóa cấu hình đã được che giá trị bí mật hoặc chạy phép kiểm tra an toàn trong tiến trình.
- **JSON/structured output của Ollama:** một request cục bộ với schema trả HTTP 400 sau 0.05 giây; response body không được ghi nhận và không retry theo giới hạn. Cần cho phép thu lỗi từ runtime hoặc một lần thử tiếp theo để phân biệt nguyên nhân.
- **Hiệu năng dịch model đang dùng:** `ollama ps` không có model nạp; không có generation thành công để đo tốc độ.
- **Usability trực quan/responsive:** mới đối chiếu source CSS/JSX; cần browser/viewport và kiểm thử người dùng để xác nhận.
- **Task 01:** trường đường dẫn trong yêu cầu còn placeholder; cần đường dẫn chính xác để đối chiếu.
- **Dữ liệu truyện và nội dung `.env`:** không kiểm tra theo ràng buộc; cần cấp phép riêng nếu muốn xác minh nội dung tương ứng.

## File chung dễ xung đột khi nhiều người sửa

| File | Vì sao dễ xung đột | Khu vực có thể cùng chạm |
|---|---|---|
| `frontend/src/App.jsx` | Một component chứa state, API calls, SSE parser và phần lớn UI | Reader, context editor, navigation, stream/error |
| `backend/app/api/books.py` | Tập trung book/chapter/context endpoints, SQL và điều phối dịch/stream | API contract, persistence, statuses, cancellation |
| `backend/app/db/database.py` | Nơi khai báo tất cả SQLite tables và additive schema changes | Mọi thay đổi sách/chương/KB/migration |
| `backend/app/schemas/books.py` | Pydantic request/response chung cho book/chapter/context | Frontend API payloads và endpoint behavior |
| `backend/app/services/translation.py` | Prompt, context assembly, sync/stream business flow | KB context, prompt versions, translation policy |
| `backend/app/services/translation_provider.py` | Config Ollama, transport, parser stream và metrics | Provider/model options, JSON output, cancellation |

## Lưu ý về Git root

Git metadata chỉ nằm trong `backend/`; branch `planning/task-02a` được tạo tại repository đó. `novel-trans/` không được Git nhận diện. Trước khi bắt đầu, repository backend đã có trạng thái `No commits yet` và các thư mục/tệp backend chưa được theo dõi (`.gitignore`, `.python-version`, `README.md`, `app/`, `package-lock.json`, `pyproject.toml`, `src/`, `tests/`, `uv.lock`). Vì vậy báo cáo trong `novel-trans/docs/` nằm ngoài repository backend và `git status` tại repository này không thể chỉ thể hiện các file báo cáo; không có code ứng dụng nào được sửa.

## Rủi ro nổi bật

1. Module 1 KB có cấu trúc, review, evidence và hiệu lực chương chưa hiện diện trong schema/API/UI.
2. Context dịch hiện tại là text thủ công theo chương, không phải dữ liệu KB đã duyệt.
3. Ollama generation/JSON output thực tế chưa xác minh được; phép thử duy nhất trả HTTP 400.
4. Schema DB thực tế chưa đối chiếu vì không được mở `data/`; source initializer không chứng minh trạng thái file DB hiện hành.
5. State/UI/streaming và API/SQL tập trung trong một số file chung, đồng thời frontend chưa có test/lint/typecheck script.
