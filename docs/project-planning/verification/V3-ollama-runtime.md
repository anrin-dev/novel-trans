# V3 — Ollama runtime và structured output

## C1. Kết quả runtime

Các lệnh cục bộ đã chạy:

```text
ollama --version
ollama version is 0.40.19

ollama ps
NAME    ID    SIZE    PROCESSOR    CONTEXT    RUNNER    UNTIL
```

`ollama ps` không liệt kê model đang nạp. `ollama list` (đọc danh sách cài đặt, không nạp/tải model) cho thấy `qwen3.5:4b` đã cài, dung lượng hiển thị `3.3 GB`; các model khác cũng có trong danh sách. Sau phép thử JSON dưới đây, `ollama ps` vẫn không có model đang nạp.

Kết quả `nvidia-smi` trước và sau phép thử:

```text
NVIDIA-SMI 610.62
NVIDIA GeForce RTX 3050 ... WDDM
Memory-Usage: 0MiB / 4096MiB
GPU-Util: 0%
No running processes found
```

Metadata Windows đọc được bằng CIM là `12th Gen Intel(R) Core(TM) i7-12700H` và `16,869,548,032` bytes physical memory. CPU quan sát được **khác** model i7-12500H nêu trong bối cảnh yêu cầu; cần xác nhận đây có phải máy mục tiêu dự kiến hay không. RAM được báo gần mức 16 GB; không suy luận hiệu năng từ thông số này.

Không có model đang nạp nên không thể xác minh GPU offload, context runtime hoặc VRAM khi inference. `ollama list` chỉ xác nhận model tag có sẵn; không chứng minh model đã được nạp hay context 8192 đang có hiệu lực.

## C2. Payload và phép thử JSON

Trong `backend/app/services/translation_provider.py:150-177`, payload ứng dụng có `model`, `messages`, `stream`, `think=false`, `options.temperature=0.3` và `options.num_ctx`; không có trường `format`. `backend/app/services/translation.py:12-25` yêu cầu đầu ra là bản dịch text; parser ở `translation_provider.py:180-217, 240-263` giải JSONL giao thức và trích `message.content`, không xác nhận schema cho nội dung đó.

Một request duy nhất tới `127.0.0.1:11434/api/chat` dùng model đã cài `qwen3.5:4b`, schema JSON object tối giản và câu tổng hợp tự soạn:

```text
HTTP 400 Bad Request
Elapsed: 0.078 seconds
Response body: (empty in captured response)
```

Không retry. Không có JSON response hoặc metrics generation; structured output runtime **không thành công/chưa xác minh được**. Model không được tự động tải; model đã có trước request theo `ollama list`.

## C3. Giới hạn phần cứng và số đo còn thiếu

Thông số xác minh được: CPU i7-12700H theo CIM; physical memory `16,869,548,032` bytes; GPU RTX 3050 nhìn thấy với 4096 MiB; Ollama 0.40.19; tag `qwen3.5:4b` đã cài; default cấu hình source `num_ctx=8192` tại `translation_provider.py:74-86`.

Chưa xác minh: model/runtime quantization chính xác từ metadata hiện có, mức VRAM/RAM khi model nạp, context thực dùng, token counts và tốc độ/độ trễ sinh, giới hạn prompt thực tế. Không kết luận một kích thước chunk cụ thể.

Để có dữ kiện chọn chunk size sau này cần đo với đầu vào tổng hợp ở nhiều độ dài: số token prompt thực, `prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`, tổng thời gian và đỉnh RAM/VRAM; đồng thời ghi nhận độ dài đầu ra và lỗi/vượt context. Chưa thực hiện các benchmark này.
