# A4 — AI và Ollama

## 1. Hiện có gì

`OllamaConfig` đọc `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`, `OLLAMA_CONTEXT_TOKENS`; default trong source là `http://127.0.0.1:11434`, `qwen3.5:4b`, 600 giây và 8192 tokens. Request gửi tới `/api/chat`, đặt `temperature=0.3`, `num_ctx` theo cấu hình và `think=false`. Prompt hệ thống và version nằm trong `translation.py`; context provider hiện chỉ nhận notes thủ công.

Streaming parser xử lý JSONL từ Ollama và đọc `message.content`; đây là parser giao thức stream, không phải parser structured output của nội dung dịch. Request hiện không truyền trường `format`/JSON schema. Do đó code ứng dụng chưa yêu cầu model trả JSON có cấu trúc.

Phép đo cục bộ: `ollama ps` trả danh sách không có model đang nạp. `nvidia-smi` thấy GPU NVIDIA GeForce RTX 3050, 4096 MiB, 0 MiB đang dùng tại thời điểm kiểm tra. Tiến trình Ollama đang chạy. Đã gửi đúng một request ngắn bằng 4 câu tiếng Anh tổng hợp với schema JSON và model `qwen3.5:4b`; request trả HTTP 400 sau 0.05 giây. Không retry theo giới hạn; không xác minh được nội dung lỗi hoặc JSON response. Không lưu văn bản thử vào repo.

## 2. Trạng thái từng hạng mục

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Cấu hình model/context/temperature/timeout | Đã triển khai | `backend/app/services/translation_provider.py:74-96, 156-175` |
| Prompt và version | Đã triển khai | `backend/app/services/translation.py:12-25` |
| Parser stream JSONL và lấy text/metrics | Đã triển khai | `backend/app/services/translation_provider.py:180-217, 240-263` |
| JSON/structured output trong request ứng dụng | Chưa triển khai | `translation_provider.py:156-175` không gửi `format` |
| Qwen JSON output trong local runtime | Không thể xác minh | Một lần thử trả HTTP 400; response body không ghi nhận |
| Hiệu năng runtime hiện tại | Không thể xác minh | Không có model trong `ollama ps`; phép gọi duy nhất thất bại |
| Thông tin GPU | Đã xác minh tại thời điểm audit | `nvidia-smi`: 4096 MiB tổng, 0 MiB đang dùng |

## 3. Bằng chứng

- `.env` được load từ project root trong `backend/app/config.py:1-11`; file tồn tại nhưng nội dung không được mở.
- Defaults/overrides và validation: `backend/app/services/translation_provider.py:74-96`.
- Ollama payload hiện tại: `backend/app/services/translation_provider.py:150-177`.
- Parse JSONL và text trong từng record: `backend/app/services/translation_provider.py:180-217, 240-263`.
- Prompt/context: `backend/app/services/translation.py:12-25, 76-84`; `backend/app/services/context.py:1-12`.
- Test mock kiểm tra model, `num_ctx`, parser, timeout và metrics: `backend/tests/test_translation.py:71-183`.

## 4. Rủi ro

- Một lần thử local nhận HTTP 400; nguyên nhân không thể xác minh do không thu được response body và giới hạn không gọi lại.
- Không có cấu hình `format` cho structured output, nên JSONL của transport không đảm bảo bản dịch có schema JSON.
- Chưa thấy tokenizer/preflight giới hạn prompt; cấu hình context cố định theo giá trị mặc định hoặc environment.
- Không đọc nội dung `.env`; giá trị runtime thực tế của model/base URL/timeout/context chưa được xác minh.
