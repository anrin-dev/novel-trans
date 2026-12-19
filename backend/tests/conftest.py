import sqlite3
import sys
from pathlib import Path

import pytest

# Ensure backend directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.db.database import get_db, init_db
from app.main import app


@pytest.fixture
def test_db(tmp_path):
    """Provide an isolated SQLite database connection for tests."""
    db_file = tmp_path / "test_novel.sqlite3"
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    init_db(conn)

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    yield conn
    app.dependency_overrides.clear()
    conn.close()
