# Bối cảnh dự án
Đồ án: web hỗ trợ dịch tiểu thuyết Anh - Việt bằng model mã nguồn mở chạy cục bộ.
Giai đoạn hiện tại tập trung Module 2 (dịch chương); Module 1 (trích xuất/duyệt
CRG) tạm hoãn. Kiến trúc phải giữ điểm nối để đưa context/KB đã xác nhận vào
dịch vụ dịch sau này.

## Ràng buộc
- Stack: Python 3.12 + FastAPI (backend), React (frontend), SQLite.
- Không gọi inference API của Gemini, GPT, Claude hoặc dịch vụ trả phí; model
  dịch tải miễn phí, chạy local qua Ollama.
- Tách provider sinh bản dịch khỏi dịch vụ nghiệp vụ và tách nguồn context khỏi
  prompt để có thể thay backend Ollama hoặc thêm context provider cho Module 1.
- Không thêm tính năng ngoài yêu cầu; không sáng tác nội dung truyện.
- Không tự thêm thư viện ngoài dependencies đã được người dùng duyệt mà chưa hỏi.
- Không đọc, in ra hay commit file .env hoặc khóa API.
- Mọi thay đổi code phải có test hoặc cách kiểm tra rõ ràng.
- Mọi lần chạy thí nghiệm phải ghi lại mô hình, phiên bản, prompt.