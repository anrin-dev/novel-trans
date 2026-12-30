import csv
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable


CJK_RE = re.compile(r"[\u2e80-\u2fff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
SENTENCE_RE = re.compile(r"[.!?。！？]+")
SPEAKER_TAG_RE = re.compile(r"\[[^\]\r\n]+(?:>[^\]\r\n]*)?\]")
WORD_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)
ENGLISH_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "at",
    "for", "with", "from", "by", "is", "are", "was", "were", "be", "been",
    "am", "can", "do", "does", "did", "has", "had", "not", "my", "your",
    "his", "her", "our", "their",
    "that", "this", "it", "he", "she", "they", "we", "you", "i", "as",
}
ENGLISH_CONTENT_WORDS = {
    "about", "after", "again", "before", "could", "does", "did", "down",
    "from", "have", "here", "just", "leave", "more", "need", "only",
    "should", "some", "still", "than", "that", "their", "there", "these",
    "they", "think", "through", "under", "very", "want", "were", "what",
    "when", "where", "which", "while", "will", "with", "would",
}


def _normalized(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _contains_whole_term(text: str, term: str) -> bool:
    normalized_term = _normalized(term)
    if not normalized_term:
        return True
    return re.search(
        rf"(?<!\w){re.escape(normalized_term)}(?!\w)",
        _normalized(text),
    ) is not None


def _contains_pronoun(text: str, pronoun: str) -> bool:
    """Match address pronouns, excluding common Vietnamese fixed phrases."""
    normalized_text = _normalized(text)
    normalized_pronoun = _normalized(pronoun)
    if normalized_pronoun not in {"ta", "tôi"}:
        return _contains_whole_term(text, pronoun)
    pattern = re.compile(rf"(?<!\w){re.escape(normalized_pronoun)}(?!\w)")
    for match in pattern.finditer(normalized_text):
        prefix = normalized_text[:match.start()].rstrip()
        if re.search(r"(?:chúng|người)$", prefix):
            continue
        return True
    return False


def _address_forms(context: dict[str, Any]) -> list[str]:
    address = context.get("address")
    if not isinstance(address, str):
        return []
    forms: list[str] = []
    for clause in address.split(";"):
        if "=" in clause:
            _, value = clause.split("=", 1)
        elif ":" in clause:
            _, value = clause.rsplit(":", 1)
        else:
            continue
        forms.extend(form.strip() for form in value.split("/") if form.strip())
    return forms


def count_sentences(text: str) -> int:
    if not text.strip():
        return 0
    pieces = [piece for piece in SENTENCE_RE.split(text) if piece.strip()]
    return len(pieces)


def strip_speaker_tags(text: str) -> str:
    return SPEAKER_TAG_RE.sub("", text)


def has_tag_echo(text: str) -> bool:
    return SPEAKER_TAG_RE.search(text) is not None


def has_cjk_leakage(text: str) -> bool:
    return bool(CJK_RE.search(text))


def has_non_latin_leakage(text: str) -> bool:
    for char in text:
        if not char.isalpha():
            continue
        try:
            if "LATIN" not in unicodedata.name(char):
                return True
        except ValueError:
            continue
    return False


def has_untranslated_english(source: str, output: str) -> bool:
    normalized_source = _normalized(strip_speaker_tags(source))
    normalized_output = _normalized(strip_speaker_tags(output))
    if not normalized_output:
        return False
    if normalized_source and normalized_output == normalized_source:
        return True

    for sentence in re.split(r"[.!?。！？]+", normalized_source):
        sentence = sentence.strip()
        if len(sentence) >= 5 and sentence in normalized_output:
            return True

    source_words = WORD_RE.findall(normalized_source)
    for index in range(len(source_words) - 1):
        phrase = " ".join(source_words[index : index + 2])
        if source_words[index] in ENGLISH_STOPWORDS and phrase in normalized_output:
            return True

    output_words = WORD_RE.findall(normalized_output)
    if not output_words:
        return False

    # ASCII is common in Vietnamese (including names and short words).  Only
    # flag a sentence-like English span: at least two function words, or a
    # function word plus two common English content words.  A copied proper
    # name or an isolated glossary term is not enough.
    stopword_count = sum(word in ENGLISH_STOPWORDS for word in output_words)
    content_count = sum(word in ENGLISH_CONTENT_WORDS for word in output_words)
    if stopword_count >= 2:
        return True
    if stopword_count >= 1 and content_count >= 2:
        return True

    source_word_set = set(source_words)
    copied = [word for word in output_words if word in source_word_set]
    return len(copied) >= 4 and stopword_count >= 1


def has_context_card_copy(output: str, context: dict[str, Any]) -> bool:
    """Detect an address card being repeated instead of translating prose."""
    normalized_output = _normalized(strip_speaker_tags(output))
    for clause in str(context.get("address", "")).split(";"):
        if "=" in clause:
            _pair, values = clause.split("=", 1)
        elif ":" in clause:
            _pair, values = clause.rsplit(":", 1)
        else:
            continue
        forms = [form.strip() for form in values.split("/") if form.strip()]
        if len(forms) >= 2 and "/".join(_normalized(form) for form in forms) in normalized_output:
            return True
    return False


def _context_list(context: dict[str, Any], key: str) -> list[str]:
    value = context.get(key, [])
    return value if isinstance(value, list) and all(isinstance(item, str) for item in value) else []


def term_accuracy(output: str, context: dict[str, Any]) -> tuple[int, int]:
    output = strip_speaker_tags(output)
    terms = _context_list(context, "terms")
    if not terms:
        return 0, 0
    checked = 0
    correct = 0
    for term in terms:
        if "=" not in term:
            continue
        checked += 1
        _source, target = (part.strip() for part in term.split("=", 1))
        if target and _normalized(target) in _normalized(output):
            correct += 1
    return correct, checked


def address_accuracy(output: str, context: dict[str, Any]) -> tuple[int, int]:
    output = strip_speaker_tags(output)
    forms = _address_forms(context)
    if not forms:
        return 0, 0
    return sum(_contains_pronoun(output, form) for form in forms), len(forms)


def pronoun_omission(output: str, context: dict[str, Any]) -> bool:
    output = strip_speaker_tags(output)
    return any(not _contains_pronoun(output, form) for form in _address_forms(context))


def post_check(
    source: str,
    output: str,
    *,
    context: dict[str, Any],
    must: Iterable[str] = (),
    must_not: Iterable[str] = (),
) -> dict[str, bool]:
    raw_output = output
    output = strip_speaker_tags(output)
    must_terms_ok = all(_contains_whole_term(output, item) for item in must)
    must_not_ok = all(not _contains_whole_term(output, item) for item in must_not)
    tag_echo = has_tag_echo(raw_output)
    untranslated_english = has_untranslated_english(source, raw_output)
    non_latin_leakage = has_non_latin_leakage(raw_output)
    context_card_copy = has_context_card_copy(raw_output, context)
    flagged = untranslated_english or non_latin_leakage
    term_correct, term_checked = term_accuracy(output, context)
    address_correct, address_checked = address_accuracy(output, context)
    return {
        "term_miss": term_checked > 0 and (flagged or term_correct != term_checked),
        "address_miss": address_checked > 0 and (flagged or address_correct != address_checked),
        "must_miss": not must_terms_ok,
        "must_not_present": not must_not_ok,
        "tag_echo": tag_echo,
        "untranslated_english": untranslated_english,
        "non_latin_leakage": non_latin_leakage,
        "context_card_copy": context_card_copy,
        "cjk_leakage": has_cjk_leakage(raw_output),
        "missing_sentence": count_sentences(output) < count_sentences(source),
        "sentence_count_mismatch": count_sentences(output) != count_sentences(source),
        "pronoun_omission": pronoun_omission(output, context),
    }


def retry_needed(check: dict[str, bool]) -> bool:
    return any(
        check[key]
        for key in (
            "term_miss",
            "address_miss",
            "must_miss",
            "must_not_present",
            "cjk_leakage",
            "missing_sentence",
            "sentence_count_mismatch",
            "pronoun_omission",
            "untranslated_english",
            "non_latin_leakage",
        )
    )


def output_is_flagged(check: dict[str, bool]) -> bool:
    return any(
        check.get(key, False)
        for key in (
            "request_error",
            "truncated",
            "untranslated_english",
            "non_latin_leakage",
        )
    )


def evaluate_rows(rows: Iterable[dict[str, Any]], output: str, context: dict[str, Any], source: str = "") -> dict[str, Any]:
    row_list = list(rows)
    check = post_check(
        source,
        output,
        context=context,
        must=(),
        must_not=(),
    )
    valid_output = not output_is_flagged(check)
    term_correct, term_checked = term_accuracy(output, context)
    address_correct, address_checked = address_accuracy(output, context)
    if not valid_output:
        term_correct = address_correct = 0
    cleaned_output = strip_speaker_tags(output)
    pair_flip = valid_output and bool(row_list) and all(row.get("target") in cleaned_output for row in row_list)
    return {
        "term_correct": term_correct,
        "term_checked": term_checked,
        "address_correct": address_correct,
        "address_checked": address_checked,
        "pair_flip": pair_flip,
    }


def export_manual_csv(path: str | Path, rows: Iterable[dict[str, Any]]) -> None:
    fieldnames = [
        "id",
        "source",
        "target",
        "output",
        "meaning_error",
        "unrelated_span_change",
        "blind_ab_winner",
        "post_edit_minutes_per_1k",
        "human_review",
    ]
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})
