# Tóm tắt tiến độ tuần — NovelTrans

NovelTrans hiện được tổ chức theo kiến trúc **Decoupled Dual-Module**: Module 1
hỗ trợ trích xuất ngữ cảnh để người dùng xem xét, chỉnh sửa và quyết định lưu;
Module 2 thực hiện dịch văn học theo chương. Quy trình giữ **Human-in-the-Loop**,
không tự động ghi nhận gợi ý của mô hình thành dữ liệu ngữ cảnh đã duyệt.

Backend hỗ trợ **Dual-Mode Provider** qua cấu hình `INFERENCE_PROVIDER`, với
`ollama` cho suy luận cục bộ và `openai_compat` cho endpoint tương thích OpenAI.
GitHub Actions có workflow CI chạy kiểm thử backend và build frontend khi push
hoặc tạo pull request vào `main`.

Notebook huấn luyện Colab dùng OPUS-100 cho 2.500 mẫu train và 200 mẫu test.
Quy trình xuất GGUF được ghi nhận với tên
`Qwen2.5-3B-Instruct.Q4_K_M.gguf`; notebook đánh giá baseline riêng sẽ đo BLEU,
chrF++ và độ trễ trung bình, không đặt trước kết quả.

| Hạng mục | Trạng thái |
|---|---|
| Liên kết deploy | [TBD] |
| Kết quả CI | [TBD] |
| BLEU trên test | [TBD] |

**Lưu ý:** notebook huấn luyện hiện bật smoke test 5 bước mặc định; cần tắt
`SMOKE_TEST` để chạy đầy đủ một epoch. Không có số liệu đánh giá BLEU/chrF++ hay
kết quả chạy CI được suy diễn trong bản tóm tắt này.
