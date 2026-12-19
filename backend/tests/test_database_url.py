from app.db.database import get_db_connection


def test_database_url_selects_absolute_sqlite_file(monkeypatch, tmp_path):
    database_file = tmp_path / "noveltrans.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_file.as_posix()}")

    connection = get_db_connection()
    connection.close()

    assert database_file.exists()


def test_database_url_rejects_non_sqlite_schemes(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/noveltrans")

    try:
        get_db_connection()
    except ValueError as error:
        assert "sqlite:///" in str(error)
    else:
        raise AssertionError("non-SQLite DATABASE_URL should be rejected")
