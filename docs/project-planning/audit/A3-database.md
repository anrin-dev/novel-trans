# A3 — Database và Data model

## 1. Hiện có gì

Schema được khai báo bằng SQLite DDL trong `backend/app/db/database.py`. Initializer tạo `chapters` (bảng chương kiểu cũ), `books` và `book_chapters`. Bảng `book_chapters` liên kết sách bằng foreign key có `ON DELETE CASCADE`, giữ số chương/title/source/context notes, bản dịch, trạng thái dịch, model/prompt metadata, metrics và timestamps. Cặp `(book_id, chapter_number)` là duy nhất.

Initializer bổ sung các cột metrics còn thiếu bằng `ALTER TABLE` trực tiếp. Không thấy thư mục `backend/migrations/` hoặc `backend/alembic.ini`. Đường dẫn DB mặc định trong code là `data/database/chapters.sqlite3`; theo ràng buộc audit, không mở file hoặc đọc nội dung trong `data/`, nên chỉ schema khai báo trong code được kiểm tra, không kết luận về schema thực tế của DB hiện có.

## 2. Trạng thái từng hạng mục

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Books, chapters, source và translation persistence | Đã triển khai trong initializer | `backend/app/db/database.py:30-71` |
| Liên kết sách → chương và duy nhất số chương trong sách | Đã triển khai | `backend/app/db/database.py:49-71` |
| Lưu context thủ công | Đã triển khai dạng chuỗi | `backend/app/db/database.py:55`; schema API `backend/app/schemas/books.py:19-28` |
| Quan hệ nhân vật có hướng A→B | Chưa triển khai | Không có bảng/cột quan hệ trong DDL hiện có |
| Cách xưng hô hai chiều (A tự xưng, A gọi B) | Chưa triển khai có cấu trúc | Chỉ có `context_notes` dạng text |
| Mốc chương hiệu lực cho quan hệ/cách gọi | Chưa triển khai | Không có dữ liệu hiệu lực trong DDL; `chapter_number` thuộc bản ghi chương |
| Trạng thái duyệt đề xuất/đã xác nhận/từ chối | Chưa triển khai cho KB | `translation_status` chỉ nhận `pending/completed/failed` |
| Bằng chứng trích từ văn bản gắn với thực thể/quan hệ | Chưa triển khai | Không có cột/bảng evidence trong DDL hiện có |
| Schema thực tế trong SQLite hiện hành | Không thể xác minh | Không đọc `data/`; cần quyền kiểm tra schema DB được cho phép |
| Hệ thống migration độc lập | Chưa triển khai theo source tree đã kiểm tra | `database.py:26-89`; không thấy migrations/Alembic paths |

## 3. Bằng chứng

- Vị trí DB và tạo thư mục khi mở connection: `backend/app/db/database.py:9-23`.
- Khai báo hai bảng cũ và book/chapter: `backend/app/db/database.py:30-71`.
- Bổ sung cột metrics bằng `ALTER TABLE`: `backend/app/db/database.py:73-87`.
- Response/API model cho bản ghi chương và các trường translation: `backend/app/schemas/books.py:35-54`.
- Update context chỉ thay chuỗi notes và `updated_at`: `backend/app/api/books.py:125-150`.
- Migration tương thích metrics được test trên DB tạm: `backend/tests/test_translation.py:258-305`.

## 4. Rủi ro

- Không có cấu trúc quan hệ/alias/evidence/review trong schema được khai báo; context tự do không biểu diễn rõ hướng quan hệ hay thời điểm hiệu lực.
- `translation_status` có tên dễ bị hiểu nhầm là trạng thái duyệt, nhưng CHECK constraint chỉ cho ba trạng thái của bản dịch.
- DDL khởi tạo và bổ sung cột nằm trong cùng module truy cập DB; thay đổi schema đồng thời với API có nguy cơ xung đột.
- Không mở dữ liệu thực tế; cần cho phép kiểm tra schema-only (không đọc row/nội dung) để xác nhận DB đang dùng đã khớp initializer hay chưa.
