# V2 — Xác minh schema SQLite

## Đường dẫn và cách kiểm tra

Theo `backend/app/db/database.py:9-12`, đường dẫn mặc định là `data/database/chapters.sqlite3`; `DATABASE_PATH` có thể override mặc định. File mặc định tồn tại. Không đọc `.env`; `DATABASE_PATH` cũng không được đặt trong process PowerShell của lần kiểm tra này, nhưng điều đó không chứng minh giá trị trong `.env` hoặc process đang chạy ứng dụng. Vì vậy schema được xác minh dưới đây là schema của file mặc định, không nhất thiết là DB đang được ứng dụng sử dụng.

Mở file bằng SQLite URI `mode=ro`, rồi chỉ truy vấn `sqlite_master` và các lệnh `PRAGMA table_info`, `foreign_key_list`, `index_list`, `index_info`. Không truy vấn bảng nghiệp vụ, không đọc row/nội dung, không gọi `init_db` và không migration. Kết quả: `FILE_EXISTS True`, `OBJECT_COUNT 3`.

## Schema thực tế tại file mặc định

### `books`

| Cột | Kiểu | Ràng buộc/metadata |
|---|---|---|
| `id` | INTEGER | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `title` | TEXT | NOT NULL |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

### `chapters`

| Cột | Kiểu | Ràng buộc/metadata |
|---|---|---|
| `id` | INTEGER | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `title` | TEXT | NOT NULL |
| `text` | TEXT | NOT NULL |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

### `book_chapters`

| Cột | Kiểu | Ràng buộc/metadata |
|---|---|---|
| `id` | INTEGER | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `book_id` | INTEGER | NOT NULL; foreign key → `books.id`, `ON DELETE CASCADE` |
| `chapter_number` | INTEGER | NOT NULL; CHECK > 0 |
| `title` | TEXT | NOT NULL |
| `source_text` | TEXT | NOT NULL |
| `context_notes` | TEXT | NOT NULL; DEFAULT `''` |
| `translated_text` | TEXT | nullable |
| `translation_status` | TEXT | NOT NULL; DEFAULT `pending`; CHECK `pending/completed/failed` |
| `model_id` | TEXT | nullable |
| `prompt_version` | TEXT | nullable |
| `translated_at` | TIMESTAMP | nullable |
| `last_error` | TEXT | nullable |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

Index duy nhất được liệt kê trên bảng: `sqlite_autoindex_book_chapters_1`, unique trên `(book_id, chapter_number)`. Metadata foreign key ghi `book_id → books.id`, `ON DELETE CASCADE`. Không có index bổ sung được trả về cho `books` hoặc `chapters`.

## Đối chiếu initializer

Initializer `backend/app/db/database.py:30-71` khai báo đúng ba bảng cùng tên và các trường cơ bản trên. Tuy nhiên `book_chapters` thực tế **chưa có** năm cột metrics:

```text
prompt_eval_count
prompt_eval_duration
eval_count
eval_duration
total_duration
```

Initializer hiện có các cột này trong DDL (`database.py:61-65`) và tự thêm cột còn thiếu bằng `ALTER TABLE` (`database.py:73-87`) khi `get_db_connection()` gọi `init_db()`. Không gọi initializer trong audit; schema trên phản ánh file trước bất kỳ tác động nào từ ứng dụng.

## Kết luận và giới hạn

- **Đã xác minh:** schema-only của file mặc định hiện có, không đọc nội dung truyện.
- **Chính xác một phần so với audit trước:** audit trước ghi schema thực tế là “Không thể xác minh”; hiện đã xác minh được schema của file mặc định và thấy thiếu các cột metrics.
- **Không thể xác minh:** DB thực sự mà process ứng dụng đang dùng nếu `.env` hoặc environment của process đặt `DATABASE_PATH` khác. Cần cung cấp đường dẫn hiệu lực hoặc cho phép kiểm tra biến cấu hình đã được che thông tin nhạy cảm.
