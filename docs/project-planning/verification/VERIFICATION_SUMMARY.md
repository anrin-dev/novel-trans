# NovelTrans — Verification summary

## 1. Nhận định audit đã xác nhận

- Chỉ tìm được một Git root: `backend/`; `novel-trans/`, `frontend/` và `docs/` không phải repo. Branch hiện tại là `planning/task-02a`. Status backend vẫn là các untracked mục đã tồn tại trước kiểm chứng; không can thiệp. Xem [V1-git-structure.md](V1-git-structure.md).
- Module 1 KB có cấu trúc, review, evidence và hiệu lực chương chưa thấy trong schema/API được kiểm tra. Context hiện là manual notes (`backend/app/services/context.py:9-12`).
- Dịch đồng bộ/streaming và hủy có triển khai trong route/provider; test fake xác nhận route đóng iterator và không lưu partial. Chưa có end-to-end Ollama thành công (`backend/app/api/books.py:227-338`; `backend/tests/test_translation.py:492-543`).
- Payload app không có `format` (`backend/app/services/translation_provider.py:156-177`).
- 27 tests đã pass trong A5 cùng phiên; Ruff và Vite build cũng pass. Không chạy lại toàn bộ suite trong bước này.

## 2. Nhận định cần sửa hoặc làm rõ

- Audit trước nói schema DB thực tế không thể xác minh. Hiện metadata-only kiểm tra file mặc định thành công; có đúng ba bảng như initializer, nhưng schema `book_chapters` đang thiếu `prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`, `total_duration`. Initializer tự thêm chúng khi được gọi (`backend/app/db/database.py:73-87`).
- File mặc định không nhất thiết là DB đang chạy: code cho phép `DATABASE_PATH` override (`database.py:9-12`), còn `.env` và environment của process ứng dụng không được đọc.
- Ollama không chỉ “không hoạt động”: CLI `0.40.19` chạy được, `qwen3.5:4b` đã cài, nhưng không có model nạp. Một request schema đã thử và nhận `HTTP 400 Bad Request`, body thu được rỗng; structured output và generation vẫn chưa xác minh thành công.
- Máy được CIM báo `i7-12700H`, không khớp i7-12500H đã nêu trong brief.

## 3. Database schema thực tế

File mặc định `data/database/chapters.sqlite3` đã được mở ở chế độ chỉ đọc và chỉ truy vấn catalog/PRAGMA. Nó có `books`, `chapters`, `book_chapters`; `book_chapters.book_id` tham chiếu `books.id` với cascade delete; unique index trên `(book_id, chapter_number)`. Các cột chi tiết và thiếu hụt metrics ghi trong [V2-database-schema.md](V2-database-schema.md). Không truy vấn row hay nội dung sách. Active DB path vẫn **Không thể xác minh** nếu cấu hình override.

## 4. Git root và workflow Agent

Git root là `novel-trans/backend/`, chưa có commit và có các tệp/thư mục untracked được liệt kê ở V1. `frontend/`, `docs/` và audit hiện tại nằm ngoài root này; thay đổi ở đó không xuất hiện trong status/commit của backend repo. Cần xác định repository boundary mong muốn trước khi dựa vào Git để phối hợp nhiều Agent.

## 5. Ollama và structured output

`ollama --version`: `0.40.19`; `ollama ps`: không có model nạp; `ollama list`: có `qwen3.5:4b` (3.3 GB). `nvidia-smi`: RTX 3050, 4096 MiB, 0 MiB dùng tại thời điểm đo. Một request JSON schema nhận 400 trong 0.078 giây, response body rỗng; không retry. Không có số đo generation/token throughput hay xác nhận JSON đầu ra.

## 6. Cần người dùng quyết định/xác nhận trước khi tiếp tục

1. Git root chính thức: giữ repository riêng `backend/` hay xác định một root quản lý cả frontend/docs? Không thay đổi root trong task này.
2. Máy mục tiêu: brief ghi i7-12500H, CIM của môi trường hiện tại ghi i7-12700H; xác nhận phần cứng nào cần dùng làm chuẩn.
3. Database runtime: cung cấp đường dẫn `DATABASE_PATH` hiệu lực hoặc cho phép kiểm tra riêng đường dẫn đã cấu hình; không cần cung cấp nội dung `.env`.
4. Ollama 400: nếu cần chẩn đoán tiếp, cung cấp body lỗi đã lọc hoặc cho phép một bước chẩn đoán được giới hạn rõ. Request trong verification này không retry.
5. Chọn chunk size: hiện thiếu token/latency/peak-memory measurements ở các độ dài đầu vào khác nhau; chưa thể xác nhận giới hạn phù hợp.

Không sửa code, database hay cấu hình và không bắt đầu Task 02B.
