from app.api.books import (
    create_book,
    create_book_chapter,
    get_book_consistency,
    update_book_context,
)
from app.api.library import get_library_consistency
from app.schemas.books import BookChapterCreate, BookContextUpdate, BookCreate
from app.services.consistency import audit_chapter


def test_audit_chapter_terms_address_and_english_leak():
    book_notes = """
Characters:
Elena (nữ, cô)
Julian (nam, ông)

Pronouns:
Julian>Elena = tôi/Chỉ huy

Terminology:
Ash Spire = Tháp Tro
Old Guard = Cận vệ Cũ
"""
    src = 'Julian looked at Elena near the Ash Spire. "Commander, the Old Guard awaits."'
    tgt = 'Julian nhìn Elena gần Ash Spire. "Chỉ huy, tôi đã gọi Cận vệ Cũ rồi."'
    report = audit_chapter(src, tgt, book_notes)
    assert report["status"] == "audited"
    assert report["checked"] == 3
    assert report["passed"] == 2
    assert report["score"] == 66.7
    types = [i["type"] for i in report["issues"]]
    assert types == ["term"]
    assert "còn giữ nguyên tiếng Anh" in report["issues"][0]["message"]

    src_no_quote = "Julian and Elena walked past the Ash Spire."
    tgt_no_quote = "Julian và Elena đi qua Tháp Tro."
    report_nq = audit_chapter(src_no_quote, tgt_no_quote, book_notes)
    assert report_nq["checked"] == 1
    assert report_nq["passed"] == 1
    assert report_nq["score"] == 100.0

    untranslated = audit_chapter(src, None, book_notes)
    assert untranslated["status"] == "untranslated"
    assert untranslated["score"] is None
    assert untranslated["checked"] == 0


def test_book_and_library_consistency_endpoints(test_db):
    b1 = create_book(BookCreate(title="Book One"), db=test_db)["id"]
    update_book_context(
        b1,
        BookContextUpdate(
            context_notes="Terminology:\niron gate = thiết môn\nwatchtower = vọng lâu"
        ),
        db=test_db,
    )
    ch1 = create_book_chapter(
        b1,
        BookChapterCreate(
            chapter_number=1,
            title="Ch 1",
            source_text="The iron gate stood beside the watchtower.",
        ),
        db=test_db,
    )
    create_book_chapter(
        b1,
        BookChapterCreate(
            chapter_number=2,
            title="Ch 2",
            source_text="The iron gate is closed.",
        ),
        db=test_db,
    )
    test_db.execute(
        "UPDATE book_chapters SET translated_text = 'Cánh thiết môn đứng cạnh tháp canh.', translation_status = 'completed' WHERE id = ?",
        (ch1["id"],),
    )
    test_db.commit()

    body = get_book_consistency(b1, db=test_db)
    assert body["checked"] == 2
    assert body["passed"] == 1
    assert body["score"] == 50.0
    assert body["translated_chapters"] == 1
    assert body["chapters"][1]["status"] == "untranslated"

    lib_body = get_library_consistency(db=test_db)
    assert lib_body["score"] == 50.0
    assert lib_body["checked"] == 2
    assert lib_body["passed"] == 1
    assert lib_body["books"][0]["book_id"] == b1


def test_consistency_flags_third_person_pronoun_drift():
    notes = "Characters:\nThe Detective (nam, anh)\nLady Cynthia (nữ, cô)"
    src = "The Detective looked at Lady Cynthia in the dark hallway."
    tgt = "Thám tử nhìn Cynthia. Hắn bước tới gần cô ấy."
    report = audit_chapter(src, tgt, book_notes=notes)
    drift_issues = [i for i in report["issues"] if i["type"] == "pronoun_drift"]
    assert len(drift_issues) == 1
    assert "hắn" in drift_issues[0]["message"]

    # No drift when character explicitly uses "hắn"
    notes_han = "Characters:\nKael (nam, hắn)"
    report_ok = audit_chapter("Kael drew his blade.", "Hắn rút kiếm.", book_notes=notes_han)
    assert [i for i in report_ok["issues"] if i["type"] == "pronoun_drift"] == []
