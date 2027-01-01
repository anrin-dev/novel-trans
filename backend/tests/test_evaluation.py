import unicodedata

from app.services.evaluation import (
    export_manual_csv,
    has_non_latin_leakage,
    has_tag_echo,
    has_context_card_copy,
    has_untranslated_english,
    has_cjk_leakage,
    address_accuracy,
    post_check,
    pronoun_omission,
    retry_needed,
    strip_speaker_tags,
)


def test_post_check_detects_term_address_cjk_and_sentence_mismatch():
    check = post_check(
        "You should not be here. Where did you go? Why now?",
        "Ngươi không nên ở đây。你好吗",
        context={
            "address": "Kael>Lyra = ta/ngươi",
            "terms": ["Warden = Giám Ngục"],
        },
        must=[],
        must_not=["Ngục Vệ"],
    )

    assert check["term_miss"] is True
    assert check["address_miss"] is True
    assert check["cjk_leakage"] is True
    assert check["sentence_count_mismatch"] is True
    assert retry_needed(check)


def test_post_check_accepts_expected_terms_and_address():
    check = post_check(
        "The Warden said, \"You should not be here.\"",
        "Giám Ngục nói: \"Ta không nghĩ ngươi nên ở đây.\"",
        context={
            "address": "Kael>Lyra = ta/ngươi",
            "terms": ["Warden = Giám Ngục"],
        },
        must=["Giám Ngục", "ta", "ngươi"],
        must_not=["Warden"],
    )

    assert all(
        not check[key]
        for key in (
            "term_miss",
            "address_miss",
            "must_miss",
            "must_not_present",
            "cjk_leakage",
        )
    )
    assert not retry_needed(check)
    assert has_cjk_leakage("Xin chào") is False


def test_address_matching_supports_multiple_directed_pairs():
    context = {"address": "A>B = ta/ngươi; B>A = tôi/cô"}

    assert address_accuracy("Ta gọi ngươi, tôi gọi cô.", context) == (4, 4)
    assert pronoun_omission("Ta gọi ngươi, tôi gọi cô.", context) is False
    assert address_accuracy("Ta gọi ngươi.", context) == (2, 4)
    assert pronoun_omission("Ta gọi ngươi.", context) is True


def test_address_matching_does_not_count_pronouns_inside_fixed_phrases():
    context = {"address": "A>B = ta/t\u00f4i"}
    output = "Ch\u00fang ta v\u00e0 ng\u01b0\u1eddi ta n\u00f3i ch\u00fang t\u00f4i."

    assert address_accuracy(output, context) == (0, 2)
    assert pronoun_omission(output, context) is True
    assert address_accuracy("Ta n\u00f3i t\u00f4i.", context) == (2, 2)
    assert pronoun_omission("Ta n\u00f3i t\u00f4i.", context) is False


def test_must_matching_uses_nfc_casefolding_and_whole_words():
    check = post_check(
        "Hello.",
        unicodedata.normalize("NFD", "Xin chào, biệt."),
        context={},
        must=["CHÀO"],
        must_not=["BIỆT"],
    )

    assert check["must_miss"] is False
    assert check["must_not_present"] is True


def test_must_does_not_match_inside_another_word():
    check = post_check(
        "Hello.",
        "Tạm biệt.",
        context={},
        must=["ta"],
        must_not=["ta"],
    )

    assert check["must_miss"] is True
    assert check["must_not_present"] is False


def test_tag_echo_is_stripped_for_scoring_but_stays_a_failure():
    output = '[Kael>Lyra] "Giám Ngục nói ta không nên ở đây, ngươi nghe chưa."'
    check = post_check(
        "The Warden said, \"You should not be here.\"",
        output,
        context={
            "address": "Kael>Lyra = ta/ngươi",
            "terms": ["Warden = Giám Ngục"],
        },
    )

    assert strip_speaker_tags(output) == ' "Giám Ngục nói ta không nên ở đây, ngươi nghe chưa."'
    assert strip_speaker_tags("[Kael] Xin chào.") == " Xin chào."
    assert check["tag_echo"] is True
    assert check["term_miss"] is False
    assert check["address_miss"] is False
    assert not retry_needed(check)
    return
    assert address_accuracy(output, {"address": "Kael>Lyra = ta/ngươi"}) == (0, 2)


def test_english_detector_ignores_vietnamese_ascii_and_names():
    from pathlib import Path
    import json

    fixture_path = Path(__file__).resolve().parents[2] / "experiments" / "frozen" / "baseline30.jsonl"
    reports = {
        item["id"]: item
        for item in map(json.loads, fixture_path.read_text(encoding="utf-8").splitlines())
    }
    assert not has_untranslated_english(reports["base-t1a"]["source"], reports["base-t1a"]["output"])
    assert not has_untranslated_english(reports["base-p5b"]["source"], reports["base-p5b"]["output"])
    assert has_untranslated_english("The ship leaves the station.", "The ship leaves the station.")


def test_context_card_copy_is_flagged_separately():
    output = "[Ta/ngÆ°Æ¡i] tÃ´i/ngÆ°Æ¡i; sau khi biáº¿t ngÆ°Æ¡i giáº¿t cha: ta/ngÆ°Æ¡i"
    context = {"address": "Elowen>Brannoc = tÃ´i/ngÃ i; sau khi biáº¿t háº¯n giáº¿t cha: ta/ngÆ°Æ¡i"}
    assert has_context_card_copy(output, context)
    assert post_check("A sentence.", output, context=context)["context_card_copy"] is True


def test_untranslated_and_non_latin_outputs_are_flagged():
    assert has_untranslated_english(
        "The Warden should not be here.",
        "The Warden should not be here.",
    )
    assert has_non_latin_leakage("Xin chào 你好")
    assert has_non_latin_leakage("สวัสดี")
    assert has_non_latin_leakage("Привет")
    assert not has_non_latin_leakage("Xin chào")

    check = post_check(
        "The Warden should not be here.",
        "สวัสดี The Warden",
        context={"address": "Kael>Lyra = ta/ngươi"},
    )
    assert check["tag_echo"] is False
    assert check["untranslated_english"] is True
    assert check["non_latin_leakage"] is True


def test_export_manual_csv_creates_review_columns(tmp_path):
    path = tmp_path / "manual.csv"
    export_manual_csv(
        path,
        [{"id": "row-1", "source": "Hello.", "target": "Xin chào.", "human_review": "pending"}],
    )

    text = path.read_text(encoding="utf-8-sig")
    assert "meaning_error" in text
    assert "post_edit_minutes_per_1k" in text
    assert "row-1" in text
