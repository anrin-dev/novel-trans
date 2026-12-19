# A1 — Frontend và UI/UX

## 1. Hiện có gì

Frontend là một ứng dụng React chạy bằng Vite. Điểm mount nằm ở `frontend/src/main.jsx`; màn hình và phần lớn state, request API, xử lý lỗi và streaming nằm chung trong `frontend/src/App.jsx`. Có một workspace gồm thư viện sách, tạo chương, danh sách chương, bàn đọc song ngữ, ghi chú ngữ cảnh theo chương và trạng thái/metrics dịch. Không thấy router riêng trong dependency hoặc entry point hiện có.

Các trường context đang là ghi chú thủ công theo nhóm nhân vật, quan hệ, giới tính, đại từ/cách xưng hô, thuật ngữ và chỉ dẫn khác. UI đọc/ghi chúng qua endpoint chapter-context. UI dịch gọi streaming endpoint, ghép sự kiện SSE `delta`, nhận `completed` và `error`; nút Hủy dùng `AbortController`.

CSS có breakpoint 1120, 900 và 620 px, bố cục cột chuyển thành xếp dọc/scroll ngang ở màn hình hẹp, focus-visible và reduced-motion. Đây là kiểm tra mã nguồn; chưa đánh giá trực quan trong trình duyệt hay với người dùng.

Taste Skill: file `.github/skills/design-taste-frontend/SKILL.md` tồn tại; `skills-lock.json` có mục `design-taste-frontend` trỏ đến `skills/taste-skill/SKILL.md`. Chỉ ghi nhận đường dẫn và tham chiếu, không đánh giá nội dung skill hay xác nhận skill đã được áp dụng.

## 2. Trạng thái từng hạng mục

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| React + Vite, entry và màn hình chính | Đã triển khai | `frontend/src/main.jsx:1-10`; `frontend/src/App.jsx:102-121, 410-795` |
| Routing riêng | Chưa triển khai | App chỉ mount `App`; không có router trong `frontend/package.json:1-20` |
| Gọi API và state | Đã triển khai | `frontend/src/App.jsx:3-29, 103-121, 191-296` |
| Màn hình dịch song ngữ và context thủ công | Đã triển khai | `frontend/src/App.jsx:635-756` |
| UI tiêu thụ KB đã duyệt / duyệt thủ công KB | Chưa triển khai | Các màn hình và thao tác trong `App.jsx:410-795` chỉ quản lý sách/chương/context notes |
| Streaming và hủy request | Đã triển khai | `frontend/src/App.jsx:298-389` |
| Responsive / hỗ trợ tương tác cơ bản | Đã triển khai một phần | `frontend/src/style.css:26-29, 422-498`; chưa có browser/UX validation |
| Taste Skill path/reference | Đã xác minh sự tồn tại | `.github/skills/design-taste-frontend/SKILL.md`; `skills-lock.json:4-8` |

## 3. Bằng chứng

- API base URL mặc định và hàm gọi API: `frontend/src/App.jsx:3-29`.
- State ứng dụng tập trung trong `App`: `frontend/src/App.jsx:102-121`; không có thư viện state riêng trong `frontend/package.json`.
- Hủy khi đổi chương/unmount và xử lý SSE: `frontend/src/App.jsx:191-211, 298-389`.
- Breakpoint responsive và bố cục đọc trên mobile: `frontend/src/style.css:422-498`.
- Build script duy nhất có liên quan đến kiểm tra UI: `frontend/package.json:6-9`.

## 4. Rủi ro

- Màn hình, API/state và parser SSE cùng tập trung trong `App.jsx`; nhiều thay đổi đồng thời trên reader/context/stream dễ xung đột.
- Context ở UI là text notes do người dùng nhập, không phải dữ liệu KB có cấu trúc hoặc trạng thái duyệt.
- Chưa xác minh trực quan về overflow, khả năng dùng bàn phím/đọc màn hình hoặc chất lượng usability ở từng viewport; cần chạy giao diện trong browser và kiểm thử tương tác để xác minh.
