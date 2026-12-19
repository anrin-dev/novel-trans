# A5 — Kiểm thử và sức khỏe dự án

## 1. Hiện có gì

Backend có pytest và Ruff trong nhóm dev của `backend/pyproject.toml`; frontend có Vite scripts `dev`, `build`, `preview`, không có test/lint/typecheck script. Frontend là JSX, không có source TypeScript trong `frontend/src`. Tests backend có `FakeProvider`, fake streaming providers/response và fixture SQLite tạm, nên có thể kiểm tra service/API mà không gọi Ollama thật.

Kết quả chạy:

| Lệnh / kiểm tra | Kết quả thô |
|---|---|
| `python -m pytest -q -p no:cacheprovider --basetemp=..\docs\project-planning\audit\.pytest-tmp-task02a` từ `backend/`, với `PYTHONDONTWRITEBYTECODE=1`, `PYTHON_DOTENV_DISABLED=1`, `PYTHONPATH=E:\Kỳ 1 - Năm 4\Đồ Án III\novel-trans\backend\.venv\Lib\site-packages` | `27 passed in 0.23s` |
| `.\.venv\Scripts\ruff.exe check app tests --no-cache` từ `backend/` | `All checks passed!` |
| `npm run build -- --outDir ..\docs\project-planning\audit\.vite-build-task02a --emptyOutDir` từ `frontend/` | Vite 7.3.8; 29 modules transformed; build thành công trong 678 ms |
| `npm run` từ project root | Fail `ENOENT`: root không có `package.json`; chạy ở `frontend/` mới là đúng scope |
| Gọi pytest trực tiếp bằng `backend\.venv\Scripts\python.exe` | Bị Windows Application Control chặn; chạy lại bằng Python hệ thống với package sẵn có trong venv và thành công |
| Typecheck / coverage | Không có script/cấu hình tương ứng được tìm thấy; không chạy |

Test đếm được 27 hàm test trong `backend/tests/` (20 ở `test_translation.py`, 7 ở `test_chapters.py`). Không có báo cáo coverage, nên phần trăm coverage không thể xác minh. Thư mục test tạm và output build tạm nằm trong `docs/project-planning/audit/` đã được dọn sau khi kiểm tra.

## 2. Trạng thái từng hạng mục

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Backend unit/API tests | Đã triển khai; pass tại lần chạy | `backend/tests/test_translation.py`, `backend/tests/test_chapters.py`; kết quả ở trên |
| FakeLLM / mock Ollama | Đã triển khai | `backend/tests/test_translation.py:33-59, 131-183, 307-387` |
| Backend lint | Đã triển khai; pass tại lần chạy | `backend/pyproject.toml:23-26`; lệnh Ruff và kết quả ở trên |
| Frontend production build | Đã triển khai; pass tại lần chạy | `frontend/package.json:6-9`; kết quả Vite ở trên |
| Frontend tests/lint/typecheck | Chưa triển khai trong scripts hiện có | `frontend/package.json:6-15` |
| Coverage đo được | Không thể xác minh | Không thấy cấu hình/chạy coverage |
| Thử nghiệm Ollama thật | Không thể xác minh kết quả sinh | Một request cục bộ nhận HTTP 400; xem A4 |

## 3. Bằng chứng

- Dependency và lệnh backend: `backend/pyproject.toml:8-27`.
- Frontend scripts/dependencies: `frontend/package.json:1-20`.
- Fake provider, parser, errors và stream test: `backend/tests/test_translation.py:33-183, 307-535`.
- Fixture tạo DB riêng bằng `tmp_path`: `backend/tests/conftest.py:16-34`.
- Không chạy migration hoặc đọc database production; test chỉ dùng fixture tạm theo code hiện có.

## 4. Rủi ro

- Không có test/lint/typecheck frontend độc lập; build không thay thế kiểm thử tương tác/runtime.
- Không có coverage report để định lượng phần mã chưa được test.
- Ràng buộc dependency backend dùng lower bounds (`>=`) trong `pyproject.toml`; kết quả môi trường khác có thể trôi phiên bản, dù lockfile hiện có.
- Tương tác model thật chưa được xác minh; tests dùng fake/mock và smoke request bị HTTP 400.
