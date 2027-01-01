import base64
import struct
import zlib

import pytest
from fastapi import HTTPException

from app.api.books import (
    create_book,
    delete_book,
    delete_book_cover,
    get_book_cover,
    list_books,
    update_book,
    upload_book_cover,
)
from app.schemas.books import BookCreate, BookUpdate, ImageDataUrlRequest


def _make_1x1_png() -> bytes:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    header = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    idat = chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    iend = chunk(b"IEND", b"")
    return header + ihdr + idat + iend


def _png_data_url(raw: bytes | None = None) -> str:
    payload = raw if raw is not None else _make_1x1_png()
    return "data:image/png;base64," + base64.b64encode(payload).decode("ascii")


def test_create_and_update_book_author_and_genre(test_db):
    book = create_book(
        BookCreate(title="Ash Meridian", author="  Le Guin  ", genre="modern_scifi"),
        db=test_db,
    )
    assert book["author"] == "Le Guin"
    assert book["cover_url"] is None

    updated = update_book(
        book["id"],
        BookUpdate(title="Ash-Grey Meridian", author="Ursula", genre="classic_fantasy"),
        db=test_db,
    )
    assert updated["title"] == "Ash-Grey Meridian"
    assert updated["author"] == "Ursula"
    assert updated["genre"] == "classic_fantasy"

    listed = list_books(db=test_db)
    assert listed[0]["author"] == "Ursula"

    with pytest.raises(HTTPException) as err:
        update_book(9999, BookUpdate(author="Nobody"), db=test_db)
    assert err.value.status_code == 404


def test_upload_get_delete_book_cover_and_validation(test_db):
    book = create_book(BookCreate(title="Covered Novel"), db=test_db)
    book_id = book["id"]
    png_bytes = _make_1x1_png()

    uploaded = upload_book_cover(
        book_id,
        ImageDataUrlRequest(data_url=_png_data_url(png_bytes)),
        db=test_db,
    )
    cover_url = uploaded["cover_url"]
    assert cover_url and cover_url.startswith(f"/books/{book_id}/cover")

    listed = list_books(db=test_db)
    assert listed[0]["cover_url"] == cover_url

    fetched = get_book_cover(book_id, db=test_db)
    assert fetched.media_type == "image/png"
    assert fetched.body == png_bytes

    bad_mime = "data:image/svg+xml;base64," + base64.b64encode(b"<svg/>").decode("ascii")
    with pytest.raises(HTTPException) as err:
        upload_book_cover(book_id, ImageDataUrlRequest(data_url=bad_mime), db=test_db)
    assert err.value.status_code == 422

    fake_png = "data:image/png;base64," + base64.b64encode(b"not-a-png").decode("ascii")
    with pytest.raises(HTTPException) as err:
        upload_book_cover(book_id, ImageDataUrlRequest(data_url=fake_png), db=test_db)
    assert err.value.status_code == 422

    huge = _make_1x1_png() + (b"\x00" * (2 * 1024 * 1024 + 10))
    with pytest.raises(HTTPException) as err:
        upload_book_cover(
            book_id, ImageDataUrlRequest(data_url=_png_data_url(huge)), db=test_db
        )
    assert err.value.status_code == 413

    del_res = delete_book_cover(book_id, db=test_db)
    assert del_res.status_code == 204
    with pytest.raises(HTTPException) as err:
        get_book_cover(book_id, db=test_db)
    assert err.value.status_code == 404
    assert list_books(db=test_db)[0]["cover_url"] is None

    upload_book_cover(
        book_id,
        ImageDataUrlRequest(data_url=_png_data_url(png_bytes)),
        db=test_db,
    )
    assert delete_book(book_id, db=test_db).status_code == 204
    assert (
        test_db.execute(
            "SELECT COUNT(*) FROM book_covers WHERE book_id = ?", (book_id,)
        ).fetchone()[0]
        == 0
    )
