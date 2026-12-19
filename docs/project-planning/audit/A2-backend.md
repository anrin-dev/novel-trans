# A2 — Backend và API

## 1. Hiện có gì

Backend dùng FastAPI. `app/main.py` đăng ký router sách/chương, CORS cho origin Vite local và `/health`. `app/api/books.py` cung cấp tạo/liệt kê sách, tạo/liệt kê chương, cập nhật context, dịch đồng bộ và dịch streaming. Endpoint cũ `POST /chapters` vẫn được đăng ký qua router riêng.

`TranslationService` xây prompt và nhận `ContextProvider` cùng `TranslationProvider` qua constructor; mặc định dùng `ManualNotesContextProvider` và Ollama. Provider có protocol riêng cho streaming. Endpoint SSE phát `delta`, sau khi nhận kết thúc thành công mới lưu bản dịch/metrics và phát `completed`; lỗi provider phát `error`. Khi generator bị hủy, route đóng iterator; provider đóng response HTTP. Lỗi Ollama không khả dụng và lỗi provider được chuyển thành lỗi HTTP hoặc SSE tương ứng.

## 2. Trạng thái từng hạng mục

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| FastAPI app, router, CORS, health | Đã triển khai | `backend/app/main.py:1-24` |
| Book/chapter/context API | Đã triển khai | `backend/app/api/books.py:31-151` |
| TranslationService / Provider / ContextProvider | Đã triển khai | `backend/app/services/translation.py:28-84`; `backend/app/services/context.py:1-12`; `backend/app/services/translation_provider.py:30-72` |
| Dịch đồng bộ và tương thích endpoint hiện có | Đã triển khai | `backend/app/api/books.py:153-224`; legacy `backend/app/api/chapters.py:12-25` |
| SSE streaming và chỉ lưu sau khi hoàn tất | Đã triển khai | `backend/app/api/books.py:227-338` |
| Hủy request và đóng stream Ollama | Đã triển khai | `backend/app/api/books.py:318-329`; `backend/app/services/translation_provider.py:219-333` |
| Context lấy từ KB đã duyệt | Chưa triển khai | `backend/app/services/context.py:9-12` chỉ trả lại manual notes |

## 3. Bằng chứng

- Router hiện đăng ký: `backend/app/main.py:19-20`; CORS methods/origins: `backend/app/main.py:9-17`.
- Endpoint stream và các event: `backend/app/api/books.py:227-338, 367-368`.
- Lỗi model không khả dụng được trả 503; lỗi provider 502: `backend/app/api/books.py:182-201, 321-325`.
- Provider/Service có thể thay thế bằng fake qua constructor/dependency: `backend/app/api/books.py:27-29`; `backend/app/services/translation.py:28-35`.
- Test có fake provider và fake stream: `backend/tests/test_translation.py:33-59, 307-387, 390-450`.

## 4. Rủi ro

- API hiện nhận context notes dạng chuỗi chapter-scoped; chưa có API/model KB, duyệt hoặc lựa chọn phiên bản hiệu lực.
- Hai luồng sync và streaming cùng cập nhật trạng thái/bản dịch; kiểm thử hiện có bao phủ thành công, lỗi và hủy, nhưng không có kiểm thử tích hợp với Ollama thật.
- Route trong `books.py` tập trung nhiều thao tác và SQL; thay đổi API/persist/stream đồng thời có thể gây xung đột.
- Không có version prefix trong các route hiện thấy; tương thích API được xác nhận ở endpoint hiện tại, không xác minh được chính sách versioning khác.
