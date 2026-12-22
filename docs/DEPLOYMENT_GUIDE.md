# Hướng dẫn triển khai NovelTrans

## Backend

Build Docker từ thư mục `backend/` (Heroku dùng `heroku.yml`; Azure Container Apps/App Service có thể build cùng Dockerfile). Cấu hình các biến sau trong môi trường chạy, không commit khóa API:

| Biến | Giá trị / mục đích |
|---|---|
| `INFERENCE_PROVIDER` | `openai_compat` khi deploy web không có Ollama/GPU. |
| `CLOUD_API_BASE_URL` | Base URL OpenAI-compatible, ví dụ URL của Groq, OpenRouter hoặc Gemini API. |
| `CLOUD_API_KEY` | API key của nhà cung cấp; lưu trong secret/config vars. |
| `CLOUD_MODEL` | Model ID mà endpoint cloud hỗ trợ. |
| `CORS_ORIGINS` | Danh sách origin frontend phân cách bằng dấu phẩy, ví dụ `https://your-app.vercel.app`. |
| `DATABASE_URL` | SQLite URL, ví dụ `sqlite:////app/data/noveltrans.db`. |
| `OLLAMA_MODEL` | Model mặc định và model fallback của Ollama; mặc định `noveltrans-ft:q4_k_m`. |
| `OLLAMA_MODEL_XIANXIA` | Model Ollama riêng cho sách tiên hiệp (tùy chọn). |
| `OLLAMA_MODEL_FANTASY_SCIFI` | Model Ollama riêng cho sách fantasy/sci-fi (tùy chọn). |
| `OLLAMA_MODEL_MODERN` | Model Ollama riêng cho sách hiện đại (tùy chọn). |

`CORS_ORIGINS` mặc định cho `localhost:5173` và `127.0.0.1:5173`. Khi cần nhiều domain, giữ hai origin local và thêm domain Vercel vào danh sách. Backend cục bộ dùng `INFERENCE_PROVIDER=ollama` và `OLLAMA_MODEL`. Các biến Ollama theo thể loại không khai báo hoặc để trống sẽ dùng `OLLAMA_MODEL`; chế độ `openai_compat` áp dụng style preset theo thể loại trong system prompt.

## Frontend

Deploy thư mục `frontend/` lên Vercel; đặt `VITE_API_BASE_URL` thành URL public của backend (không kèm path API). `frontend/vercel.json` hỗ trợ điều hướng SPA về `index.html`.

## Lưu trữ SQLite

Container cloud thường có filesystem tạm thời: dữ liệu SQLite trong `/app/data` có thể mất khi container bị thay/restart. Để giữ dữ liệu, gắn persistent volume vào `/app/data` và giữ `DATABASE_URL=sqlite:////app/data/noveltrans.db`.
