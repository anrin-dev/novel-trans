import io
import json
import urllib.error
import urllib.request

from app.services.consistency import audit_chapter
from app.services.extraction import (
    extract_chapter_context_fast,
    parse_extraction_json,
    prepare_extraction_excerpt,
)
from app.services.translation import _format_context_lines
from app.services.translation_provider import OllamaConfig, OllamaTranslationProvider


class _FakeHttpResponse:
    def __init__(self, body: dict):
        self._buf = io.BytesIO(json.dumps(body, ensure_ascii=False).encode("utf-8"))

    def read(self):
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _MockLocalProvider:
    model_id = "mock-ollama-8b"

    def __init__(self, response: str):
        self.response = response
        self.calls = []

    def translate(self, system_prompt, user_prompt, **kwargs):
        self.calls.append((system_prompt, user_prompt, kwargs))
        return self.response


def test_prepare_extraction_excerpt_short_and_long():
    short = "Elena stood beside the gate."
    assert prepare_extraction_excerpt(short, max_chars=6000) == short

    head = "HEAD " * 900
    dialogue_mid = '\n\n"Commander, wait here!" Julian shouted.\n\n'
    filler = ("middle filler sentence. " * 250)
    tail = "TAIL " * 600
    long_text = head + filler + dialogue_mid + filler + tail

    excerpt = prepare_extraction_excerpt(long_text, max_chars=6000)
    assert len(excerpt) <= 6200
    assert "HEAD" in excerpt
    assert "Commander, wait here!" in excerpt
    assert "TAIL" in excerpt


def test_parse_extraction_json_strips_fences_and_deduplicates():
    raw = """```json
    {
      "characters": ["Elena (nữ, cô)", "elena (nữ, cô)"],
      "relationships": ["Elena & Julian: cấp trên - cấp dưới"],
      "pronouns": ["Julian>Elena = tôi/Chỉ huy"],
      "glossary": ["[dia_danh] Ash Spire = Tháp Tro", "[DIA_DANH] ash spire = tháp tro"]
    }
    ```"""
    parsed = parse_extraction_json(raw)
    assert parsed["characters"] == ["Elena (nữ, cô)"]
    assert parsed["glossary"] == ["[dia_danh] Ash Spire = Tháp Tro"]
    assert parsed["pronouns"] == ["Julian>Elena = tôi/Chỉ huy"]


def test_extract_chapter_context_fast_prefers_gemini(monkeypatch):
    monkeypatch.setenv("CONTEXT_EXTRACTION_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-123")
    monkeypatch.delenv("GEMINI_EXTRACTION_MODEL", raising=False)

    captured = {}

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        return _FakeHttpResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "characters": ["Elena (nữ, cô)"],
                                            "relationships": [],
                                            "pronouns": ["Julian>Elena = tôi/Chỉ huy"],
                                            "glossary": ["[dia_danh] Ash Spire = Tháp Tro"],
                                        },
                                        ensure_ascii=False,
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    fallback = _MockLocalProvider("{}")
    result = extract_chapter_context_fast("Elena looked at Ash Spire.", fallback_provider=fallback)

    assert result["extractor"] == "gemini:gemini-3.5-flash-lite"
    assert isinstance(result["elapsed_ms"], int)
    assert result["glossary"] == ["[dia_danh] Ash Spire = Tháp Tro"]
    assert fallback.calls == []
    assert "generativelanguage.googleapis.com" in captured["url"]
    assert "gemini-3.5-flash-lite" in captured["url"]


def test_parse_extraction_json_filters_parroted_placeholders():
    raw = json.dumps(
        {
            "characters": [
                "Detective (nam/nữ/khác, đại từ ngôi 3)",
                "Lady Cynthia (nữ/nữ, cô)",
                "masked figure (khác)",
            ],
            "pronouns": [
                "Speaker>Listener = xưng/gọi",
                "Detective>Cynthia = tôi/cô",
            ],
            "glossary": [
                "dia_danh",
                "[dia_danh] English Term = Tiếng Việt",
                "[dia_danh] Silver District = Khu Bạc",
            ],
            "relationships": [],
        },
        ensure_ascii=False,
    )
    parsed = parse_extraction_json(raw)
    assert parsed["characters"] == ["Lady Cynthia (nữ, cô)", "masked figure (khác)"]
    assert parsed["pronouns"] == ["Detective>Cynthia = tôi/cô"]
    assert parsed["glossary"] == ["[dia_danh] Silver District = Khu Bạc"]


def test_extract_chapter_context_fast_retries_404_with_default_model(monkeypatch):
    monkeypatch.setenv("CONTEXT_EXTRACTION_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-123")
    monkeypatch.setenv("GEMINI_EXTRACTION_MODEL", "gemini-2.5-flash")

    seen_urls = []

    def fake_urlopen(req, timeout=0):
        seen_urls.append(req.full_url)
        if "gemini-2.5-flash" in req.full_url:
            raise urllib.error.HTTPError(
                req.full_url, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"deprecated")
            )
        return _FakeHttpResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "characters": ["Cynthia (nữ, cô)"],
                                            "relationships": [],
                                            "pronouns": [],
                                            "glossary": ["[dia_danh] Silver Palace = Cung Bạc"],
                                        },
                                        ensure_ascii=False,
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    result = extract_chapter_context_fast("Cynthia entered Silver Palace.")
    assert len(seen_urls) == 2
    assert "gemini-2.5-flash" in seen_urls[0]
    assert "gemini-3.5-flash-lite" in seen_urls[1]
    assert result["extractor"] == "gemini:gemini-3.5-flash-lite"
    assert result["glossary"] == ["[dia_danh] Silver Palace = Cung Bạc"]


def test_extract_chapter_context_fast_falls_back_to_local_ollama(monkeypatch):
    monkeypatch.setenv("CONTEXT_EXTRACTION_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-123")

    def failing_urlopen(req, timeout=0):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)

    captured_payload = {}

    def fake_ollama_translate(self, system_prompt, user_prompt, **kwargs):
        captured_payload.update(kwargs)
        return json.dumps(
            {
                "characters": ["Julian (nam, ông)"],
                "relationships": [],
                "pronouns": [],
                "glossary": ["[to_chuc] Old Guard = Cận vệ Cũ"],
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(OllamaTranslationProvider, "translate", fake_ollama_translate)
    provider = OllamaTranslationProvider(OllamaConfig(model="noveltrans-sailor2-8b:q4_k_m"))

    result = extract_chapter_context_fast("Julian served in Old Guard.", fallback_provider=provider)
    assert result["extractor"] == "local:noveltrans-sailor2-8b:q4_k_m (fallback)"
    assert result["glossary"] == ["[to_chuc] Old Guard = Cận vệ Cũ"]
    assert captured_payload["num_predict"] == 512
    assert captured_payload["num_ctx"] == 4096
    assert captured_payload["format"] == "json"


def test_extract_chapter_context_fast_respects_local_mode(monkeypatch):
    monkeypatch.setenv("CONTEXT_EXTRACTION_PROVIDER", "local")
    monkeypatch.setenv("GEMINI_API_KEY", "should-not-be-used")

    def fail_if_called(req, timeout=0):
        raise AssertionError("Gemini must not be called when mode=local")

    monkeypatch.setattr(urllib.request, "urlopen", fail_if_called)
    fallback = _MockLocalProvider(
        '{"characters": [], "relationships": [], "pronouns": [], "glossary": ["[vat_pham] Brass Key = Chìa đồng"]}'
    )
    result = extract_chapter_context_fast("She found the Brass Key.", fallback_provider=fallback)
    assert result["extractor"] == "local:mock-ollama-8b"
    assert len(fallback.calls) == 1
    assert fallback.calls[0][2]["num_predict"] == 512
    assert fallback.calls[0][2]["num_ctx"] == 4096


def test_category_prefix_stripped_in_lora_prompt_and_consistency():
    notes = """
Terminology:
[dia_danh] Ash Spire = Tháp Tro
[to_chuc] Old Guard = Cận vệ Cũ
"""
    _reg, lines = _format_context_lines([notes], "modern_scifi")
    terms_line = next(line for line in lines if line.startswith("terms: "))
    assert "[dia_danh]" not in terms_line
    assert "[to_chuc]" not in terms_line
    assert "Ash Spire = Tháp Tro" in terms_line
    assert "Old Guard = Cận vệ Cũ" in terms_line

    audit = audit_chapter(
        "They marched from Ash Spire with the Old Guard.",
        "Họ hành quân từ Tháp Tro cùng Cận vệ Cũ.",
        book_notes=notes,
    )
    assert audit["checked"] == 2
    assert audit["passed"] == 2
    assert audit["score"] == 100.0


def test_genre_aware_extraction_prompt(monkeypatch):
    monkeypatch.setenv("CONTEXT_EXTRACTION_PROVIDER", "local")
    captured_modern = _MockLocalProvider("{}")
    extract_chapter_context_fast(
        "The detective walked in.",
        fallback_provider=captured_modern,
        genre="modern_scifi",
    )
    assert "avoid 'hắn'" in captured_modern.calls[0][1]

    captured_fantasy = _MockLocalProvider("{}")
    extract_chapter_context_fast(
        "The knight drew his sword.",
        fallback_provider=captured_fantasy,
        genre="classic_fantasy",
    )
    assert "hắn, y, chàng, lão" in captured_fantasy.calls[0][1]
