# V4 — Kiểm tra ngẫu nhiên các nhận định audit

| Nhận định được kiểm | Kết quả | Bằng chứng và giới hạn |
|---|---|---|
| Streaming/cancellation nằm trong code và hoạt động | **Chính xác một phần** | SSE route ở `backend/app/api/books.py:227-338` phát `delta/completed/error`, bắt `CancelledError` ở dòng 318 và đóng iterator ở dòng 326-329. Provider đóng response ở `backend/app/services/translation_provider.py:324-331`. Test fake đóng stream và không lưu partial ở `backend/tests/test_translation.py:492-543`. Đây là test route/provider giả; chưa xác minh end-to-end qua Ollama thật. |
| Context hiện được lấy từ manual notes | **Chính xác** | `ManualNotesContextProvider.get_context()` chỉ trả `manual_notes.strip()` (`backend/app/services/context.py:9-12`). `TranslationService._build_prompt()` gọi context provider rồi thêm context được người dùng nhập vào prompt (`backend/app/services/translation.py:76-91`). |
| Initializer tạo ba bảng hiện có | **Chính xác một phần** | DDL source tạo `chapters`, `books`, `book_chapters` (`backend/app/db/database.py:30-71`). File DB mặc định cũng có ba tên bảng, nhưng `book_chapters` thực tế thiếu năm metrics columns mà initializer thêm tại `database.py:73-87`. |
| Translation provider thiếu `format` trong payload | **Chính xác** | Payload tại `backend/app/services/translation_provider.py:156-175` không có khóa `format`. Ollama chấp nhận/không chấp nhận schema trong runtime là kết quả riêng; request thử nhận HTTP 400, body rỗng. |
| State/API/UI phần lớn tập trung trong `App.jsx` | **Chính xác** | Một `function App()` ở `frontend/src/App.jsx:102`; state khai báo tại dòng 103-121, API/streaming tại 298-389 và JSX màn hình tiếp tục tới cuối component. |
| Tests được báo cáo pass thực sự tồn tại | **Chính xác** | Có 20 test functions trong `backend/tests/test_translation.py` và 7 trong `test_chapters.py`; fake provider/stream và fixture tạm có tại `test_translation.py:33-59, 307-535` và `conftest.py:16-34`. Kết quả chạy trong A5 cùng phiên: `27 passed in 0.23s`. Không chạy lại trong bước này vì kết quả A5 đã có và không có thay đổi code ứng dụng giữa hai bước. |

## Điều chỉnh so với PROJECT_AUDIT

1. Nhận định “schema DB thực tế chưa xác minh” cần thu hẹp: schema-only của **file mặc định** đã xác minh; nó có ba bảng như initializer, nhưng thiếu các cột metrics. Không thể xác nhận file mặc định là file thực sự dùng nếu `.env`/process có `DATABASE_PATH` override.
2. CPU tại môi trường hiện tại được CIM báo là i7-12700H, khác i7-12500H trong bối cảnh. Cần xác nhận máy mục tiêu.
3. Ollama có version và model tag cài; model không nạp. Một request JSON schema trả 400 với body rỗng, không có generation thành công.
4. Các kết luận còn lại trong bảng cross-check phù hợp với source/test evidence và các giới hạn đã nêu.
