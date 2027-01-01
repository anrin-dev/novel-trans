from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import quote

from app.core.config import create_translation_provider
from app.services.translation_provider import (
    OllamaTranslationProvider,
    TranslationProvider,
)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
TERM_CATEGORIES = ("dia_danh", "to_chuc", "vat_pham", "ky_nang", "danh_hieu", "khac")
MAX_EXTRACTION_SOURCE_CHARS = 6_000
_QUOTE_RE = re.compile(r'["“”]')
_EXTRACTION_KEYS = ("characters", "relationships", "pronouns", "glossary")
_TERM_CAT_SET = set(TERM_CATEGORIES)
_TERM_CAT_PREFIX_RE = re.compile(r"^\[[a-z0-9_-]+\]\s*", re.IGNORECASE)
_BAD_GLOSSARY_SRC = {
    "english term",
    "original english",
    "english",
    "term",
    *_TERM_CAT_SET,
}
_BAD_GLOSSARY_TGT = {
    "tiếng việt",
    "bản dịch tiếng việt",
    "vietnamese translation",
    "vietnamese",
    "",
}
_BAD_CHAR_SUBSTRINGS = (
    "nam/nữ",
    "đại từ ngôi 3",
    "third-person",
    "gender,",
)
_BAD_PRONOUN_SUBSTRINGS = (
    "self_pronoun",
    "address_term",
    "xưng/gọi",
    "speaker>listener",
)

STRUCTURED_EXTRACTION_SYSTEM_PROMPT = """You extract translation context from English literary fiction for English-to-Vietnamese translation.
Return ONLY a valid JSON object with exactly these 4 string-array keys:
- "characters": up to 12 real characters present in <source_text>, each formatted as "Name (gender, pronoun)". Use EXACTLY ONE gender word (nam, nữ, or khác — never write slashes) and ONE plain Vietnamese third-person pronoun with NO quotes around it.
- "pronouns": up to 12 address pairs ONLY for characters who actually speak to each other in <source_text>, each formatted as "Speaker>Listener = self/address" using natural Vietnamese pronouns suited to the story's setting and relationship.
- "glossary": up to 15 proper nouns, places, factions, artifacts, skills, or titles found in <source_text>, each formatted as "[tag] Original English = Vietnamese translation", where tag is strictly one of: dia_danh, to_chuc, vat_pham, ky_nang, danh_hieu, khac. Every item MUST include both the English term and its Vietnamese translation separated by "=".
- "relationships": up to 10 concise Vietnamese relationship descriptions formatted as "A & B: short Vietnamese description".

Strict rules:
- Skip items already listed in <existing_book_context>.
- Never copy schema instructions, bare tag names, or placeholder words.
- Do not invent facts not supported by <source_text>.
- Output raw JSON only, no markdown fences, no commentary."""


def prepare_extraction_excerpt(
    source_text: str,
    max_chars: int = MAX_EXTRACTION_SOURCE_CHARS,
) -> str:
    """Keep full text if short; otherwise sample head + dialogue-rich middle + tail."""
    text = (source_text or "").strip()
    if len(text) <= max_chars:
        return text

    head_len = int(max_chars * 0.6)
    mid_len = int(max_chars * 0.2)
    tail_len = max_chars - head_len - mid_len

    head = text[:head_len].rstrip()
    tail = text[-tail_len:].lstrip() if tail_len > 0 else ""

    middle_pool = text[head_len : max(head_len, len(text) - tail_len)].strip()
    middle_slice = ""
    if middle_pool and mid_len > 0:
        paragraphs = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", middle_pool) if p.strip()]
        dialogue_paras = [p for p in paragraphs if _QUOTE_RE.search(p)]
        if dialogue_paras:
            picked: list[str] = []
            used = 0
            for para in dialogue_paras:
                if used + len(para) + 2 > mid_len:
                    if not picked:
                        picked.append(para[:mid_len].rstrip())
                    break
                picked.append(para)
                used += len(para) + 2
            middle_slice = "\n\n".join(picked)
        else:
            start = max(0, (len(middle_pool) - mid_len) // 2)
            middle_slice = middle_pool[start : start + mid_len].strip()

    parts = [p for p in (head, middle_slice, tail) if p]
    return "\n\n[...]\n\n".join(parts)


def _clean_extraction_item(key: str, raw_item: str) -> str | None:
    item = raw_item.strip()
    if not item:
        return None
    lower = item.casefold()

    if key == "glossary":
        without_cat = _TERM_CAT_PREFIX_RE.sub("", item).strip()
        if "=" in without_cat:
            src, tgt = (part.strip() for part in without_cat.split("=", 1))
        elif ":" in without_cat:
            src, tgt = (part.strip() for part in without_cat.split(":", 1))
        else:
            return None
        if src.casefold() in _BAD_GLOSSARY_SRC or tgt.casefold() in _BAD_GLOSSARY_TGT:
            return None
        if not src or not tgt:
            return None
        return item

    if key == "characters":
        if any(bad in lower for bad in _BAD_CHAR_SUBSTRINGS):
            return None
        item = re.sub(r"\bnữ\s*/\s*nữ\b", "nữ", item, flags=re.IGNORECASE)
        item = re.sub(r"\bnam\s*/\s*nam\b", "nam", item, flags=re.IGNORECASE)
        item = re.sub(r"\bkhác\s*/\s*khác\b", "khác", item, flags=re.IGNORECASE)
        return item.strip()

    if key == "pronouns":
        if any(bad in lower for bad in _BAD_PRONOUN_SUBSTRINGS):
            return None
        if ">" not in item or "=" not in item:
            return None
        return item

    return item


def parse_extraction_json(raw_text: str) -> dict[str, list[str]]:
    """Robustly parse JSON extraction output into 4 deduplicated, cleaned string lists."""
    empty: dict[str, list[str]] = {key: [] for key in _EXTRACTION_KEYS}
    if not isinstance(raw_text, str) or not raw_text.strip():
        return empty

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()

    parsed: Any = None
    try:
        parsed = json.loads(cleaned)
    except (TypeError, json.JSONDecodeError):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except (TypeError, json.JSONDecodeError):
                parsed = None

    if not isinstance(parsed, dict):
        return empty

    result: dict[str, list[str]] = {}
    for key in _EXTRACTION_KEYS:
        values = parsed.get(key, [])
        if not isinstance(values, list):
            values = []
        deduped: list[str] = []
        seen_lower: set[str] = set()
        for value in values:
            if not isinstance(value, str):
                continue
            item = _clean_extraction_item(key, value)
            if not item:
                continue
            norm = item.casefold()
            if norm in seen_lower:
                continue
            seen_lower.add(norm)
            deduped.append(item)
        result[key] = deduped
    return result


def _scrub_secret(text: str, secret: str) -> str:
    if not secret:
        return text
    return text.replace(secret, "[REDACTED]")


class GeminiContextExtractor:
    """Fast context extractor backed by Gemini Flash using pure stdlib HTTP."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.api_key = (
            os.getenv("GEMINI_API_KEY", "").strip()
            if api_key is None
            else api_key.strip()
        )
        self.model = (
            os.getenv("GEMINI_EXTRACTION_MODEL", DEFAULT_GEMINI_MODEL).strip()
            or DEFAULT_GEMINI_MODEL
            if model is None
            else model.strip()
        )
        self.timeout_seconds = (
            float(os.getenv("GEMINI_EXTRACTION_TIMEOUT_SECONDS", "25"))
            if timeout_seconds is None
            else float(timeout_seconds)
        )

    def _call_endpoint(self, url: str, headers: dict[str, str], body: bytes) -> str:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Gemini returned an unexpected response structure.") from exc
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Gemini returned empty extraction output.")
        return text.strip()

    def extract_raw(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
                "maxOutputTokens": 1024,
            },
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        primary_url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{quote(self.model, safe='')}:generateContent"
        )
        primary_headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        try:
            return self._call_endpoint(primary_url, primary_headers, body)
        except urllib.error.HTTPError as err:
            if err.code == 404 and self.model != DEFAULT_GEMINI_MODEL:
                fallback_url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{quote(DEFAULT_GEMINI_MODEL, safe='')}:generateContent"
                )
                try:
                    text = self._call_endpoint(fallback_url, primary_headers, body)
                    self.model = DEFAULT_GEMINI_MODEL
                    return text
                except Exception as fb_err:
                    raise RuntimeError(
                        _scrub_secret(
                            f"Gemini fallback model {DEFAULT_GEMINI_MODEL} failed: {fb_err}",
                            self.api_key,
                        )
                    ) from None
            if err.code in {400, 401, 403} and self.api_key.startswith("AQ."):
                vertex_url = (
                    f"https://aiplatform.googleapis.com/v1/publishers/google/models/"
                    f"{quote(self.model, safe='')}:generateContent?key={quote(self.api_key, safe='')}"
                )
                try:
                    return self._call_endpoint(
                        vertex_url,
                        {"Content-Type": "application/json"},
                        body,
                    )
                except Exception as v_err:
                    raise RuntimeError(
                        _scrub_secret(f"Gemini Vertex Express request failed: {v_err}", self.api_key)
                    ) from None
            detail = _scrub_secret(
                err.read(300).decode("utf-8", errors="replace"),
                self.api_key,
            )
            raise RuntimeError(f"Gemini HTTP {err.code}: {detail}") from None
        except Exception as err:
            raise RuntimeError(
                _scrub_secret(f"Gemini request failed: {err}", self.api_key)
            ) from None


def extract_chapter_context_fast(
    source_text: str,
    existing_book_context: dict | None = None,
    fallback_provider: TranslationProvider | None = None,
    genre: str = "general",
) -> dict[str, Any]:
    """Hybrid fast extraction: Gemini Flash first when configured, else optimized local Ollama."""
    t0 = time.perf_counter()
    excerpt = prepare_extraction_excerpt(source_text)
    existing_json = json.dumps(
        existing_book_context or {}, ensure_ascii=False, sort_keys=True
    )
    if genre in {"classic_fantasy", "xianxia"}:
        genre_hint = (
            "Genre/register: classic_fantasy — prefer literary/archaic Vietnamese "
            "3rd-person pronouns (hắn, y, chàng, lão for male; nàng, thị for female)."
        )
    else:
        genre_hint = (
            "Genre/register: modern — prefer natural contemporary Vietnamese "
            "3rd-person pronouns (anh, cậu, ông for male; cô, chị, bà for female); "
            "avoid 'hắn' unless clearly a villain or hostile stranger."
        )
    user_prompt = (
        f"{genre_hint}\n"
        "<existing_book_context>\n"
        f"{existing_json}\n"
        "</existing_book_context>\n"
        "<source_text>\n"
        f"{excerpt}\n"
        "</source_text>\n\n"
        "Extract ONLY new characters, relationships, address/pronoun pairs, and "
        "categorized glossary terms. Return JSON only."
    )

    mode = os.getenv("CONTEXT_EXTRACTION_PROVIDER", "auto").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_error: Exception | None = None

    if mode in {"auto", "gemini"} and gemini_key:
        gemini = GeminiContextExtractor(api_key=gemini_key)
        try:
            raw = gemini.extract_raw(STRUCTURED_EXTRACTION_SYSTEM_PROMPT, user_prompt)
            parsed = parse_extraction_json(raw)
            return {
                **parsed,
                "extractor": f"gemini:{gemini.model}",
                "elapsed_ms": round((time.perf_counter() - t0) * 1000),
            }
        except Exception as exc:
            gemini_error = exc
            if mode == "gemini":
                raise RuntimeError(f"Gemini extraction failed: {exc}") from None

    provider = fallback_provider or create_translation_provider()
    local_override_model = os.getenv("OLLAMA_EXTRACTION_MODEL", "").strip()
    if local_override_model and isinstance(provider, OllamaTranslationProvider):
        from app.services.translation_provider import OllamaConfig

        cfg = provider.config
        provider = OllamaTranslationProvider(
            OllamaConfig(
                base_url=cfg.base_url,
                model=local_override_model,
                timeout_seconds=cfg.timeout_seconds,
                context_tokens=cfg.context_tokens,
                temperature=cfg.temperature,
            )
        )
    if isinstance(provider, OllamaTranslationProvider):
        raw = provider.translate(
            STRUCTURED_EXTRACTION_SYSTEM_PROMPT,
            user_prompt,
            temperature=0.1,
            format="json",
            num_predict=512,
            num_ctx=4096,
        )
    else:
        try:
            raw = provider.translate(
                STRUCTURED_EXTRACTION_SYSTEM_PROMPT,
                user_prompt,
                temperature=0.1,
                format="json",
                num_predict=512,
                num_ctx=4096,
            )
        except TypeError:
            try:
                raw = provider.translate(
                    STRUCTURED_EXTRACTION_SYSTEM_PROMPT,
                    user_prompt,
                    temperature=0.1,
                    format="json",
                )
            except TypeError:
                raw = provider.translate(
                    STRUCTURED_EXTRACTION_SYSTEM_PROMPT,
                    user_prompt,
                )

    raw_text = getattr(raw, "text", raw)
    parsed = parse_extraction_json(raw_text if isinstance(raw_text, str) else "")
    extractor_label = f"local:{getattr(provider, 'model_id', 'unknown')}"
    if gemini_error is not None:
        extractor_label = f"{extractor_label} (fallback)"
    return {
        **parsed,
        "extractor": extractor_label,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000),
    }
