"""Reset the local NovelTrans account so a forgotten password can be replaced.

Run from the repository root or backend directory:
    python backend/scripts/reset_local_account.py
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import get_db_connection


def main() -> None:
    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM sessions")
        deleted_users = conn.execute("DELETE FROM users").rowcount
        conn.commit()
    finally:
        conn.close()
    print(
        f"Đã xóa {deleted_users} tài khoản cục bộ và toàn bộ phiên đăng nhập. "
        "Bạn có thể mở lại NovelTrans và tạo tài khoản mới trong mục Cài đặt."
    )


if __name__ == "__main__":
    main()
