"""Generate & strictly validate Phase 4 v2 augmentation rows (Sailor2-8B v2).

Produces 304 new rows (280 train + 24 val) targeting the 4 measured blind spots
of the original 720-row dataset:
  1. multi_paragraph        (90 train + 6 val): 3-6 paragraphs, mixed prose/dialogue/short beats
  2. dialogue_pingpong      (70 train + 6 val): 4-7 alternating unattributed turns, 2-way address
  3. real_previous          (60 train + 6 val): 2-4 paragraphs + genuine 1-line Vietnamese previous
  4. literary_c1_distractor (60 train + 6 val): 2-4 C1/C2 literary paragraphs + real & distractor terms

Outputs (resumable):
  - data/datagen_v2/aug_raw.jsonl
  - data/datagen_v2/aug_review.csv (UTF-8-SIG)

Zero test/val leakage: dynamically blocks all names/books/sources from data/eval/*
and data/train/val.jsonl plus live test chapter names.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import os
import random
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.context import (  # noqa: E402
    JSONL_FIELDS,
    SPEAKER_TAG_RE,
    build_context_prompt,
)
from app.services.evaluation import (  # noqa: E402
    _contains_pronoun,
    _contains_whole_term,
    has_cjk_leakage,
    has_context_card_copy,
    has_non_latin_leakage,
    has_tag_echo,
    has_untranslated_english,
)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
OUTPUT_DIR = PROJECT_ROOT / "data" / "datagen_v2"
RAW_JSONL = OUTPUT_DIR / "aug_raw.jsonl"
REVIEW_CSV = OUTPUT_DIR / "aug_review.csv"

LEAK_CHECK_FILES = [
    PROJECT_ROOT / "data" / "eval" / "test_pairs_tagged.jsonl",
    PROJECT_ROOT / "data" / "eval" / "test_pairs_untagged.jsonl",
    PROJECT_ROOT / "data" / "eval" / "test_chapters.jsonl",
    PROJECT_ROOT / "data" / "eval" / "baseline30.jsonl",
    PROJECT_ROOT / "data" / "eval" / "smoke.jsonl",
    PROJECT_ROOT / "data" / "train" / "val.jsonl",
]

EXTRA_FORBIDDEN_NAMES = {
    "elena",
    "julian",
    "vance",
    "cynthia",
    "sera",
    "silver palace",
    "silver quarter",
    "ash meridian",
    "outpost nine",
}

TITLE_STOPWORDS = {
    "lady", "lord", "king", "queen", "duke", "earl", "sir", "captain",
    "elder", "master", "prince", "princess", "commander", "doctor", "prof",
    "professor", "general", "colonel", "admiral", "major", "warden", "archmage",
    "the", "and", "of",
}

# Strictly keep only genuine loanwords commonly preserved in Vietnamese prose
# so C1/C2 literary words like parchment/twilight/crouched/marble/click are ALWAYS rejected!
ALLOWED_LOANWORDS = {
    "neon", "laser", "radar", "plasma", "rune", "robot", "pixel",
    "video", "radio", "taxi", "cafe", "piano", "guitar", "sofa",
    "camera", "album", "virus", "delta", "alpha", "beta", "gamma", "omega",
    "zero", "gram", "meter", "kilomet", "drone", "sonar", "hologram",
    "mana", "aura", "golem", "lich", "proton", "neutron", "electron",
    "argon", "xenon", "cobalt", "silicon", "chrome", "carbon", "volt", "watt",
    "quasar", "pulsar", "nova", "modem", "server", "cyber", "chip", "euro",
    "dollar", "cent", "inch", "mile", "knot", "bar", "kelvin", "celsius",
    "meter", "liter", "ton", "mega", "giga", "tera", "nano", "bismuth",
}

TRAIN_NAME_POOL: dict[str, list[tuple[str, str, str]]] = {
    "classic_fantasy": [
        ("Arden", "nam", "hắn"), ("Bramwell", "nam", "chàng"), ("Cedric", "nam", "hắn"),
        ("Dorian", "nam", "y"), ("Eamon", "nam", "ông"), ("Faelan", "nam", "chàng"),
        ("Garrick", "nam", "gã"), ("Halvar", "nam", "ông"), ("Idris", "nam", "hắn"),
        ("Jareth", "nam", "chàng"), ("Korvin", "nam", "hắn"), ("Loric", "nam", "anh"),
        ("Malcor", "nam", "lão"), ("Nolan", "nam", "chàng"), ("Oswin", "nam", "ông"),
        ("Perrin", "nam", "chàng"), ("Quentin", "nam", "hắn"), ("Rowan", "nam", "chàng"),
        ("Sorin", "nam", "y"), ("Theron", "nam", "ông"), ("Ulrich", "nam", "lão"),
        ("Varek", "nam", "hắn"), ("Aurelia", "nữ", "nàng"), ("Brielle", "nữ", "nàng"),
        ("Calista", "nữ", "cô"), ("Delphine", "nữ", "nàng"), ("Elara", "nữ", "nàng"),
        ("Freya", "nữ", "nàng"), ("Gwendolyn", "nữ", "bà"), ("Helena", "nữ", "bà"),
        ("Iliana", "nữ", "nàng"), ("Jacinda", "nữ", "nàng"), ("Katarina", "nữ", "nàng"),
        ("Linnea", "nữ", "cô"), ("Morwen", "nữ", "bà"), ("Nerissa", "nữ", "nàng"),
        ("Ophelia", "nữ", "nàng"), ("Portia", "nữ", "nàng"), ("Rowena", "nữ", "bà"),
        ("Sylvana", "nữ", "nàng"), ("Thalia", "nữ", "nàng"), ("Verena", "nữ", "bà"),
        ("Ygritte", "nữ", "nàng"), ("Zephira", "nữ", "nàng"),
    ],
    "modern_scifi": [
        ("Anders", "nam", "anh"), ("Benson", "nam", "ông"), ("Callum", "nam", "anh"),
        ("Devon", "nam", "cậu"), ("Emmett", "nam", "anh"), ("Finley", "nam", "cậu"),
        ("Graham", "nam", "ông"), ("Hector", "nam", "ông"), ("Isaac", "nam", "anh"),
        ("Jonas", "nam", "anh"), ("Kieran", "nam", "anh"), ("Lachlan", "nam", "cậu"),
        ("Marcus", "nam", "anh"), ("Nathan", "nam", "anh"), ("Oliver", "nam", "cậu"),
        ("Parker", "nam", "anh"), ("Rafael", "nam", "anh"), ("Silas", "nam", "ông"),
        ("Trevor", "nam", "anh"), ("Victor", "nam", "ông"), ("Wesley", "nam", "cậu"),
        ("Xavier", "nam", "anh"), ("Astrid", "nữ", "cô"), ("Bianca", "nữ", "cô"),
        ("Camille", "nữ", "cô"), ("Daphne", "nữ", "cô"), ("Evelyn", "nữ", "bà"),
        ("Fiona", "nữ", "cô"), ("Gemma", "nữ", "cô"), ("Hannah", "nữ", "cô"),
        ("Ingrid", "nữ", "bà"), ("Joanna", "nữ", "cô"), ("Keiko", "nữ", "cô"),
        ("Lauren", "nữ", "cô"), ("Maya", "nữ", "cô"), ("Noemi", "nữ", "cô"),
        ("Phoebe", "nữ", "cô"), ("Rachel", "nữ", "cô"), ("Simone", "nữ", "bà"),
        ("Tessa", "nữ", "cô"), ("Valerie", "nữ", "cô"), ("Wendy", "nữ", "bà"),
        ("Zara", "nữ", "cô"),
    ],
}

VAL_NAME_POOL: dict[str, list[tuple[str, str, str]]] = {
    "classic_fantasy": [
        ("Alastair", "nam", "ông"), ("Balthazar", "nam", "lão"), ("Caelum", "nam", "chàng"),
        ("Dunstan", "nam", "hắn"), ("Edric", "nam", "chàng"), ("Godfrey", "nam", "ông"),
        ("Henrik", "nam", "hắn"), ("Lysander", "nam", "chàng"),
        ("Amaryllis", "nữ", "nàng"), ("Beatrice", "nữ", "nàng"), ("Cordelia", "nữ", "nàng"),
        ("Emmeline", "nữ", "bà"), ("Genevieve", "nữ", "nàng"), ("Imogen", "nữ", "nàng"),
        ("Lavinia", "nữ", "nàng"), ("Melisande", "nữ", "bà"),
    ],
    "modern_scifi": [
        ("Arthur", "nam", "ông"), ("Bernard", "nam", "ông"), ("Clifford", "nam", "anh"),
        ("Dominic", "nam", "anh"), ("Gabriel", "nam", "anh"), ("Kenneth", "nam", "cậu"),
        ("Malcolm", "nam", "ông"), ("Preston", "nam", "cậu"),
        ("Abigail", "nữ", "cô"), ("Bridget", "nữ", "cô"), ("Claire", "nữ", "cô"),
        ("Dorothy", "nữ", "bà"), ("Eleanor", "nữ", "bà"), ("Miriam", "nữ", "cô"),
        ("Natalie", "nữ", "cô"), ("Rebecca", "nữ", "cô"),
    ],
}

# Quota specification: (split, type, register) -> count
# Total = 280 train + 24 val = 304 rows
QUOTA_SPEC: dict[tuple[str, str, str], int] = {
    # Train (280)
    ("train", "multi_paragraph", "classic_fantasy"): 45,
    ("train", "multi_paragraph", "modern_scifi"): 45,
    ("train", "dialogue_pingpong", "classic_fantasy"): 35,
    ("train", "dialogue_pingpong", "modern_scifi"): 35,
    ("train", "real_previous", "classic_fantasy"): 30,
    ("train", "real_previous", "modern_scifi"): 30,
    ("train", "literary_c1_distractor", "classic_fantasy"): 30,
    ("train", "literary_c1_distractor", "modern_scifi"): 30,
    # Val (24)
    ("val", "multi_paragraph", "classic_fantasy"): 3,
    ("val", "multi_paragraph", "modern_scifi"): 3,
    ("val", "dialogue_pingpong", "classic_fantasy"): 3,
    ("val", "dialogue_pingpong", "modern_scifi"): 3,
    ("val", "real_previous", "classic_fantasy"): 3,
    ("val", "real_previous", "modern_scifi"): 3,
    ("val", "literary_c1_distractor", "classic_fantasy"): 3,
    ("val", "literary_c1_distractor", "modern_scifi"): 3,
}

TYPE_PREFIX = {
    "multi_paragraph": "mp",
    "dialogue_pingpong": "dp",
    "real_previous": "rp",
    "literary_c1_distractor": "lc",
}

FANTASY_SCENES = [
    "an abandoned watchtower during a sleet storm",
    "a candlelit scriptorium filled with decaying ledgers",
    "the crumbling cellar beneath a royal mint",
    "a lantern-lit ferry crossing a misty border river",
    "a stone aqueduct overlooking a besieged valley",
    "a courtyard after a duel in the rain",
    "an apothecary cellar smelling of sulfur and dry herbs",
    "a bell tower before a midnight curfew",
    "a flooded catacomb guarded by rusted iron gates",
    "a winter war-council tent near a frozen pass",
    "a quiet abbey orchard at dusk",
    "a ruined observatory on a jagged coastal cliff",
    "an auction house for forbidden relics",
    "a blacksmith forge during an eclipse",
    "a damp harbor warehouse stacked with spice crates",
]

SCIFI_SCENES = [
    "a depressurized airlock aboard a drifting freighter",
    "an orbital relay station losing power during solar flare",
    "a flooded subway tunnel beneath a neon megacity",
    "a cryo-bay where one pod woke six hours early",
    "an arid outpost monitoring seismic anomalies",
    "a cramped cockpit approaching a fractured asteroid ring",
    "a sterile bio-lab after a containment alarm",
    "a dimly lit archive room storing legacy magnetic tapes",
    "a rainy rooftop landing pad above smog-choked alleys",
    "a deep-sea mining rig after sonar contact vanished",
    "a quarantine checkpoint at a bustling spaceport",
    "an abandoned terraforming dome overgrown with frost-moss",
    "a subterranean server vault humming with failing coolants",
    "a tram car stalled between upper and lower tiers",
    "a glass observation deck overlooking a tidally locked moon",
]

ADDRESS_PAIRS_FANTASY = [
    ("thần/bệ hạ", "trẫm/khanh"),
    ("tại hạ/tiền bối", "lão phu/tiểu hữu"),
    ("muội/huynh", "huynh/muội"),
    ("ta/ngươi", "ta/ngươi"),
    ("thiếp/chàng", "chàng/thiếp"),
    ("con/sư phụ", "ta/con"),
    ("thuộc hạ/đại nhân", "bản tọa/ngươi"),
    ("tôi/ngài", "ta/cậu"),
    ("đệ/sư huynh", "huynh/đệ"),
    ("cháu/lão bà", "bà/cháu"),
]

ADDRESS_PAIRS_SCIFI = [
    ("tôi/chỉ huy", "tôi/anh"),
    ("em/anh", "anh/em"),
    ("cháu/chú", "chú/cháu"),
    ("tôi/cô", "cô/tôi"),
    ("tôi/ngài", "tôi/cậu"),
    ("con/mẹ", "mẹ/con"),
    ("tớ/cậu", "cậu/tớ"),
    ("em/chị", "chị/em"),
    ("tôi/giáo sư", "tôi/cô"),
    ("tôi/sếp", "anh/cậu"),
]

INVENTED_LIST_RE = re.compile(r"^\s*\d+\.\s+")
LABEL_PREFIX_RE = re.compile(r"^\s*(?:dịch|bản dịch|translation)\s*:", re.IGNORECASE)
CHAR_ENTRY_RE = re.compile(r"^([^()]+?)\s*\((nam|nữ|khác),\s*([^()\"'“”]+?)\)$")
ASCII_WORD_RE = re.compile(r"\b[a-z]{4,}\b")
VN_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]",
    re.IGNORECASE,
)

DISTRACTOR_POOL: dict[str, list[tuple[str, str]]] = {
    "classic_fantasy": [
        ("blood chalice", "chén máu"),
        ("starstone", "tinh thạch"),
        ("ash cloak", "áo choàng tro"),
        ("iron crown", "vương miện sắt"),
        ("bone flute", "sáo xương"),
        ("frost altar", "tế đàn băng"),
        ("moon sigil", "ấn trăng"),
        ("ember lantern", "đèn lồng than hồng"),
        ("obsidian ring", "nhẫn hắc diện thạch"),
        ("velvet ledger", "sổ cái nhung"),
        ("copper compass", "la bàn đồng"),
        ("storm bridle", "dây cương bão"),
        ("ivory mask", "mặt nạ ngà"),
        ("thorn wand", "đũa gai"),
        ("gilded harp", "đàn hạc mạ vàng"),
        ("salt hourglass", "đồng hồ cát muối"),
        ("amber vial", "lọ hổ phách"),
        ("brass chime", "chuông đồng"),
        ("runed gauntlet", "găng tay phù văn"),
        ("oak scepter", "quyền trượng sồi"),
        ("crimson banner", "cờ đỏ thẫm"),
        ("hollow key", "chìa khóa rỗng"),
        ("silver goblet", "cốc bạc"),
        ("wax seal", "con dấu sáp"),
    ],
    "modern_scifi": [
        ("quantum tether", "dây neo lượng tử"),
        ("plasma lance", "thương plasma"),
        ("cryo capsule", "khoang ngủ đông"),
        ("neural visor", "kính bảo hộ thần kinh"),
        ("ion thruster", "động cơ đẩy ion"),
        ("void beacon", "đèn hiệu hư không"),
        ("carbon blade", "lưỡi dao carbon"),
        ("phase key", "chìa khóa pha"),
        ("gravity anchor", "mỏ neo trọng lực"),
        ("flux coil", "cuộn cảm biến thông lượng"),
        ("pulse carbine", "súng carbine xung"),
        ("oxygen canister", "bình dưỡng khí"),
        ("thermal shroud", "áo chắn nhiệt"),
        ("magnetic boot", "ủng từ tính"),
        ("stasis crate", "thùng ngưng đọng"),
        ("optical prism", "lăng kính quang học"),
        ("relay dish", "ăng-ten chuyển tiếp"),
        ("bio-filter", "bộ lọc sinh học"),
        ("titanium brace", "nẹp titan"),
        ("fusion cell", "pin nhiệt hạch"),
        ("sonar buoy", "phao sonar"),
        ("docking clamp", "kẹp cập bến"),
        ("static mesh", "lưới tĩnh điện"),
        ("copper fuse", "cầu chì đồng"),
    ],
}


def load_dotenv_key(name: str = "GEMINI_API_KEY") -> str:
    val = os.getenv(name, "").strip()
    if val:
        return val
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == name:
                return v.strip().strip('"').strip("'")
    return ""


def build_leakage_blocklist() -> tuple[set[str], set[str], set[str], set[str]]:
    forbidden_full_names: set[str] = set(EXTRA_FORBIDDEN_NAMES)
    forbidden_tokens: set[str] = set()
    forbidden_books: set[str] = set()
    forbidden_source_prefixes: set[str] = set()

    for name in EXTRA_FORBIDDEN_NAMES:
        for tok in re.findall(r"[a-z]+", name.lower()):
            if len(tok) >= 3 and tok not in TITLE_STOPWORDS:
                forbidden_tokens.add(tok)

    for path in LEAK_CHECK_FILES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            book = row.get("book")
            if isinstance(book, str) and book.strip():
                forbidden_books.add(book.strip())
            src = row.get("source")
            if isinstance(src, str) and src.strip():
                norm_src = unicodedata.normalize("NFC", src).casefold()
                norm_src = re.sub(r"\s+", " ", norm_src).strip()
                forbidden_source_prefixes.add(norm_src[:80])
            ctx = row.get("context") or {}
            if isinstance(ctx, dict):
                for char_entry in ctx.get("characters") or []:
                    if not isinstance(char_entry, str):
                        continue
                    name = char_entry.split("(")[0].strip().lower()
                    if not name:
                        continue
                    forbidden_full_names.add(name)
                    for tok in re.findall(r"[a-z]+", name):
                        if len(tok) >= 3 and tok not in TITLE_STOPWORDS:
                            forbidden_tokens.add(tok)
    return forbidden_full_names, forbidden_tokens, forbidden_books, forbidden_source_prefixes


def verify_name_pools(forbidden_tokens: set[str]) -> None:
    train_tokens: set[str] = set()
    val_tokens: set[str] = set()
    for reg, pool in TRAIN_NAME_POOL.items():
        for name, gender, pronoun in pool:
            tok = name.lower()
            assert tok not in forbidden_tokens, f"TRAIN name {name} collides with forbidden eval/val token!"
            assert tok not in train_tokens, f"Duplicate TRAIN name {name} in {reg}"
            train_tokens.add(tok)
    for reg, pool in VAL_NAME_POOL.items():
        for name, gender, pronoun in pool:
            tok = name.lower()
            assert tok not in forbidden_tokens, f"VAL name {name} collides with forbidden eval/val token!"
            assert tok not in train_tokens, f"VAL name {name} collides with TRAIN_NAME_POOL!"
            assert tok not in val_tokens, f"Duplicate VAL name {name} in {reg}"
            val_tokens.add(tok)


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\r?\n\s*\r?\n", text.strip()) if p.strip()]


def starts_with_quote(text: str) -> bool:
    stripped = SPEAKER_TAG_RE.sub("", text).strip()
    return stripped.startswith(('"', "“", "‘"))


def is_fully_quoted_narration(src_para: str, tgt_para: str) -> bool:
    if starts_with_quote(src_para):
        return False
    t = tgt_para.strip()
    return (t.startswith(('"', "“")) and t.endswith(('"', "”")))


def extract_term_pairs(terms: list[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in terms:
        if not isinstance(item, str) or "=" not in item:
            continue
        cleaned = re.sub(r"^\[[a-z0-9_-]+\]\s*", "", item.strip(), flags=re.IGNORECASE)
        src, tgt = (part.strip() for part in cleaned.split("=", 1))
        if src and tgt:
            pairs.append((src, tgt))
    return pairs


def extract_address_clauses(address: str | None) -> list[tuple[str, str, str]]:
    """Return list of (pair_label, self_pronoun, listener_pronoun)."""
    if not address or not isinstance(address, str):
        return []
    out: list[tuple[str, str, str]] = []
    for clause in address.split(";"):
        clause = clause.strip()
        if "=" not in clause:
            continue
        pair, vals = (p.strip() for p in clause.split("=", 1))
        if "/" not in vals:
            continue
        p_self, p_other = (p.strip() for p in vals.split("/", 1))
        if pair and p_self and p_other:
            out.append((pair, p_self, p_other))
    return out


def find_stray_english_words(
    source: str,
    target: str,
    allowed_names: set[str],
    term_pairs: list[tuple[str, str]],
) -> list[str]:
    src_no_tags = SPEAKER_TAG_RE.sub("", source)
    # Build lowercase allow set: character names, right-hand term tokens, small loanwords
    allow: set[str] = set(ALLOWED_LOANWORDS)
    for n in allowed_names:
        for tok in re.findall(r"[a-z]+", n.lower()):
            allow.add(tok)
    for _src_t, tgt_t in term_pairs:
        for tok in re.findall(r"[a-z]+", tgt_t.lower()):
            allow.add(tok)

    src_lower_words = set(ASCII_WORD_RE.findall(src_no_tags.lower()))
    # Also ignore words that only appear capitalized (likely proper nouns in prose)
    src_capitalized_only: set[str] = set()
    for w in src_lower_words:
        matches = re.findall(rf"\b{re.escape(w)}\b", src_no_tags, flags=re.IGNORECASE)
        if matches and all(m[0].isupper() for m in matches):
            src_capitalized_only.add(w)

    stray: list[str] = []
    # Check ONLY pure-ASCII tokens in target (Vietnamese accented words won't match [a-z]{4,})
    for match in re.finditer(r"(?<![A-Za-zÀ-ỹ])[a-z]{4,}(?![A-Za-zÀ-ỹ])", target):
        word = match.group(0)
        if word in src_lower_words and word not in allow and word not in src_capitalized_only:
            # Skip common Vietnamese unaccented syllables of length >= 4 that happen to match English?
            # e.g., 'sang', 'mang', 'long', 'loan', 'chat', 'than', 'tram', 'rung', 'cung', 'dong', 'bang', 'ngon', 'gian', 'hang', 'khong', 'trong', 'dung', 'chan', 'trai', 'ngay', 'theo', 'vang', 'lang', 'quay', 'them', 'thay'
            # Those rarely overlap English literary prose except:
            vn_homographs = {
                "long", "sang", "rang", "bang", "hang", "mang", "tang", "vang",
                "gang", "ping", "hung", "sung", "dung", "lung", "mung", "rung",
                "bung", "cung", "wing", "ring", "king", "sing", "song", "chat",
                "than", "chan", "phan", "ngan", "tram", "clam", "slam", "plan",
                "main", "pain", "rain", "vain", "gain", "lain", "thin", "chin",
                "shin", "spin", "trim", "brim", "grim", "from", "prom", "them",
                "then", "when", "chop", "shop", "stop", "drop", "crop", "prop",
                "hand", "land", "sand", "band", "bend", "lend", "mend", "send",
                "tend", "wind", "bind", "find", "kind", "mind", "tong", "gong",
                "dong", "kong", "pong", "loan", "moan", "groan", "lean", "mean",
                "bean", "dean", "jean", "wean", "none", "bone", "cone", "done",
                "gone", "hone", "lone", "tone", "zone", "line", "mine", "nine",
                "pine", "vine", "wine", "fine", "dine", "name", "same", "tame",
                "came", "dame", "fame", "game", "lame", "take", "make", "sake",
                "bake", "cake", "fake", "lake", "rake", "wake", "date", "fate",
                "gate", "hate", "late", "mate", "rate", "sate", "thai", "khai",
                "nhai", "phai", "trai", "quay", "they", "ngay", "theo", "trong",
                "song", "chay", "quay", "xong", "nang", "nhat", "phan", "nham",
            }
            if word in vn_homographs:
                continue
            stray.append(word)
    return sorted(set(stray))


def validate_row(
    row: dict[str, Any],
    *,
    expected_split: str,
    expected_type: str,
    expected_register: str,
    forbidden_full_names: set[str],
    forbidden_tokens: set[str],
    forbidden_books: set[str],
    other_pool_tokens: set[str],
    seen_source_prefixes: set[str],
) -> list[str]:
    reasons: list[str] = []
    if set(row.keys()) != JSONL_FIELDS:
        missing = sorted(JSONL_FIELDS - set(row.keys()))
        extra = sorted(set(row.keys()) - JSONL_FIELDS)
        return [f"keys mismatch missing={missing} extra={extra}"]

    if row.get("split") != expected_split:
        reasons.append(f"split={row.get('split')} != {expected_split}")
    if row.get("type") != expected_type:
        reasons.append(f"type={row.get('type')} != {expected_type}")
    if row.get("register") != expected_register:
        reasons.append(f"register={row.get('register')} != {expected_register}")
    if row.get("pair_id") is not None:
        reasons.append("pair_id must be None")
    if not isinstance(row.get("tagged"), bool):
        reasons.append("tagged must be bool")
    if row.get("book") in forbidden_books:
        reasons.append(f"book leakage: {row.get('book')}")

    src = row.get("source")
    tgt = row.get("target")
    ctx = row.get("context")
    must = row.get("must")
    must_not = row.get("must_not")

    if not isinstance(src, str) or not src.strip():
        return ["empty source"]
    if not isinstance(tgt, str) or not tgt.strip():
        return ["empty target"]
    if not isinstance(ctx, dict):
        return ["context must be dict"]
    if not isinstance(must, list) or not all(isinstance(x, str) for x in must):
        reasons.append("must must be list[str]")
        must = []
    if not isinstance(must_not, list) or not all(isinstance(x, str) for x in must_not):
        reasons.append("must_not must be list[str]")
        must_not = []

    # Dedup source
    norm_src = re.sub(r"\s+", " ", unicodedata.normalize("NFC", src).casefold()).strip()
    if norm_src[:80] in seen_source_prefixes:
        reasons.append("duplicate source prefix")

    # Characters validation + leakage
    chars = ctx.get("characters", [])
    allowed_names: set[str] = set()
    if chars is not None:
        if not isinstance(chars, list) or not all(isinstance(c, str) for c in chars):
            reasons.append("characters must be list[str]")
            chars = []
        for c in chars:
            m = CHAR_ENTRY_RE.match(c.strip())
            if not m:
                reasons.append(f"bad character format: {c!r}")
                continue
            cname = m.group(1).strip()
            allowed_names.add(cname)
            if cname.lower() in forbidden_full_names:
                reasons.append(f"forbidden char name: {cname}")
            for tok in re.findall(r"[a-z]+", cname.lower()):
                if len(tok) >= 3 and tok not in TITLE_STOPWORDS:
                    if tok in forbidden_tokens:
                        reasons.append(f"forbidden name token in characters: {tok}")
                    if tok in other_pool_tokens:
                        reasons.append(f"cross-split pool name leakage: {tok}")

    # Check source prose for forbidden full names (whole word)
    src_lower = src.lower()
    for fname in forbidden_full_names:
        if len(fname) >= 4 and re.search(rf"(?<!\w){re.escape(fname)}(?!\w)", src_lower):
            reasons.append(f"forbidden name in source: {fname}")

    # Check tagged consistency
    has_src_tag = bool(SPEAKER_TAG_RE.search(src))
    if row["tagged"] and not has_src_tag:
        reasons.append("tagged=True but no [A>B] tag in source")
    if not row["tagged"] and has_src_tag:
        reasons.append("tagged=False but found [A>B] tag in source")

    # Paragraph parity & category length constraints
    src_paras = split_paragraphs(src)
    tgt_paras = split_paragraphs(tgt)
    if len(src_paras) != len(tgt_paras):
        reasons.append(f"para mismatch src={len(src_paras)} tgt={len(tgt_paras)}")
    else:
        n = len(src_paras)
        if expected_type == "multi_paragraph" and not (3 <= n <= 7):
            reasons.append(f"multi_paragraph needs 3-7 paras, got {n}")
        elif expected_type == "dialogue_pingpong" and not (4 <= n <= 8):
            reasons.append(f"dialogue_pingpong needs 4-8 paras, got {n}")
        elif expected_type == "real_previous" and not (2 <= n <= 5):
            reasons.append(f"real_previous needs 2-5 paras, got {n}")
        elif expected_type == "literary_c1_distractor" and not (2 <= n <= 5):
            reasons.append(f"literary_c1_distractor needs 2-5 paras, got {n}")

        for i, (sp, tp) in enumerate(zip(src_paras, tgt_paras), start=1):
            if LABEL_PREFIX_RE.search(tp):
                reasons.append(f"para {i} starts with label prefix")
            if INVENTED_LIST_RE.search(tp) and not INVENTED_LIST_RE.search(sp):
                reasons.append(f"para {i} has invented numbering")
            if is_fully_quoted_narration(sp, tp):
                reasons.append(f"para {i} wraps narration in enclosing quotes")

    # Language & output cleanliness
    if has_tag_echo(tgt):
        reasons.append("speaker tag leaked into target")
    if has_cjk_leakage(tgt):
        reasons.append("CJK leakage in target")
    if has_non_latin_leakage(tgt):
        reasons.append("non-Latin leakage in target")
    if has_untranslated_english(src, tgt):
        reasons.append("untranslated English span in target")
    if has_context_card_copy(tgt, ctx):
        reasons.append("context card copied into target")

    terms = ctx.get("terms", [])
    if terms is not None and (not isinstance(terms, list) or not all(isinstance(t, str) for t in terms)):
        reasons.append("terms must be list[str]")
        terms = []
    term_pairs = extract_term_pairs(terms or [])

    stray_en = find_stray_english_words(src, tgt, allowed_names, term_pairs)
    if stray_en:
        reasons.append(f"stray English words in target: {stray_en[:5]}")

    # Check source is pure English (reject accidental Vietnamese words like "ngài ơi" in source)
    if VN_DIACRITIC_RE.search(src):
        reasons.append("Vietnamese diacritics leaked into English source")

    # Check word counts
    src_words = len(SPEAKER_TAG_RE.sub("", src).split())
    if expected_type == "multi_paragraph" and not (65 <= src_words <= 320):
        reasons.append(f"multi_paragraph word count out of range: {src_words}")
    elif expected_type == "literary_c1_distractor" and not (70 <= src_words <= 300):
        reasons.append(f"literary_c1_distractor word count out of range: {src_words}")
    elif expected_type == "dialogue_pingpong" and not (45 <= src_words <= 280):
        reasons.append(f"dialogue_pingpong word count out of range: {src_words}")
    elif expected_type == "real_previous" and not (45 <= src_words <= 260):
        reasons.append(f"real_previous word count out of range: {src_words}")

    # Check category-specific constraints
    addr_clauses = extract_address_clauses(ctx.get("address"))
    if expected_type == "dialogue_pingpong":
        if len(chars or []) < 2:
            reasons.append("dialogue_pingpong needs >=2 characters")
        if len(addr_clauses) < 2:
            reasons.append(f"dialogue_pingpong needs bidirectional address (2 clauses), got {ctx.get('address')!r}")
        else:
            for _pair, p_self, p_other in addr_clauses:
                if not _contains_pronoun(tgt, p_self):
                    reasons.append(f"missing address self pronoun {p_self!r}")
                if not _contains_pronoun(tgt, p_other):
                    reasons.append(f"missing address listener pronoun {p_other!r}")
        quote_paras = sum(1 for p in src_paras if '"' in p or "“" in p)
        if quote_paras < 4:
            reasons.append(f"dialogue_pingpong needs >=4 dialogue paragraphs, got {quote_paras}")

    if expected_type == "real_previous":
        prev = ctx.get("previous")
        if not isinstance(prev, str) or not prev.strip():
            reasons.append("real_previous needs non-empty string previous")
        else:
            if "\n" in prev or "\r" in prev:
                reasons.append("previous must be single line")
            if not (35 <= len(prev.strip()) <= 240):
                reasons.append(f"previous length out of range: {len(prev.strip())}")
            prev_norm = unicodedata.normalize("NFC", prev.strip()).casefold()
            tgt_norm = unicodedata.normalize("NFC", tgt).casefold()
            # Reject if any >=25 char span of previous is echoed verbatim into target
            if len(prev_norm) >= 25:
                for start in range(0, len(prev_norm) - 24, 5):
                    chunk = prev_norm[start : start + 25].strip()
                    if len(chunk) >= 25 and chunk in tgt_norm:
                        reasons.append("target echoes previous text verbatim")
                        break

    if expected_type == "literary_c1_distractor":
        if len(term_pairs) < 4:
            reasons.append(f"literary_c1_distractor needs >=4 terms (2+ real, 2+ distractor), got {len(term_pairs)}")
        real_hits = 0
        distractor_hits = 0
        for s_term, t_term in term_pairs:
            in_src = _contains_whole_term(src, s_term)
            in_tgt = _contains_whole_term(tgt, t_term)
            if in_src:
                real_hits += 1
                if not in_tgt:
                    reasons.append(f"in-source term missing in target: {s_term}={t_term}")
            else:
                distractor_hits += 1
                if in_tgt:
                    reasons.append(f"distractor term hallucinated into target: {s_term}={t_term}")
        if real_hits < 2 or distractor_hits < 2:
            reasons.append(f"need >=2 real and >=2 distractor terms, got real={real_hits}, distractor={distractor_hits}")
    else:
        # For non-distractor categories, verify any in-source term is respected
        for s_term, t_term in term_pairs:
            if _contains_whole_term(src, s_term) and not _contains_whole_term(tgt, t_term):
                reasons.append(f"in-source term missing in target: {s_term}={t_term}")

    # Verify must / must_not lists
    for m_item in must:
        if not m_item.strip():
            continue
        if not (_contains_whole_term(tgt, m_item) or _contains_pronoun(tgt, m_item)):
            reasons.append(f"must item missing in target: {m_item!r}")
    for mn_item in must_not:
        if not mn_item.strip():
            continue
        if _contains_whole_term(tgt, mn_item):
            reasons.append(f"must_not item found in target: {mn_item!r}")

    # Verify rendered prompt fits comfortably under MAX_SEQ_LEN=2048
    try:
        prompt_text = build_context_prompt(
            src,
            register=expected_register,
            characters=ctx.get("characters"),
            address=ctx.get("address"),
            terms=ctx.get("terms"),
            previous=ctx.get("previous"),
        )
        if len(prompt_text) + len(tgt) > 5500:
            reasons.append(f"total chars too long: {len(prompt_text) + len(tgt)}")
    except Exception as exc:
        reasons.append(f"build_context_prompt failed: {exc}")

    return reasons


def call_gemini(api_key: str, model: str, system_prompt: str, user_prompt: str, timeout: float = 90.0) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.78,
            "responseMimeType": "application/json",
            "maxOutputTokens": 8192,
        },
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            if not isinstance(text, str) or not text.strip():
                raise RuntimeError("Empty Gemini response text")
            return text.strip()
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = (2 ** attempt) * 2.5 + random.uniform(0.2, 1.2)
                time.sleep(wait)
                continue
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Gemini HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt < 3:
                time.sleep((2 ** attempt) * 2.0 + random.uniform(0.2, 1.0))
                continue
            raise RuntimeError(f"Gemini call failed after retries: {exc}") from exc
    raise RuntimeError(f"Gemini failed: {last_err}")


SYSTEM_PROMPT = """You are a senior English-to-Vietnamese literary novel translator and dataset curator.
Generate ONLY a valid JSON object: {"items": [ ... ]}.
CRITICAL: "source" MUST be 100% pure English prose (NEVER mix Vietnamese words or diacritics into "source"!).
Every Vietnamese "target" MUST be natural, idiomatic, publication-grade literary prose — ZERO untranslated English words (even C1/C2 nouns/adjectives/verbs like parchment, twilight, crouched, marble, click, barometric, blackout, reconnaissance MUST be translated into Vietnamese!), ZERO CJK characters, ZERO speaker tags like [A>B] in target, ZERO labels like "Dịch:", ZERO invented numbered lists (1. 2. 3.), and ZERO wrapping narration paragraphs in quotes.
Preserve EXACT paragraph structure: if "source" has N paragraphs separated by "\\n\\n", "target" MUST have EXACTLY N paragraphs separated by "\\n\\n".
In "characters", format strictly as "Name (nam, pronoun)" or "Name (nữ, pronoun)" with NO quotes around the Vietnamese 3rd-person pronoun.
Use ONLY the exact character names supplied in the prompt."""


def build_batch_prompt(
    *,
    split: str,
    row_type: str,
    register: str,
    count: int,
    rng: random.Random,
) -> str:
    pool = TRAIN_NAME_POOL[register] if split == "train" else VAL_NAME_POOL[register]
    scenes = FANTASY_SCENES if register == "classic_fantasy" else SCIFI_SCENES
    addr_pairs = ADDRESS_PAIRS_FANTASY if register == "classic_fantasy" else ADDRESS_PAIRS_SCIFI

    style_desc = (
        "classic fantasy / historical mystery (cổ trang, huyền huyễn phương Tây hoặc trinh thám cổ điển; văn phong trầm, trang trọng)"
        if register == "classic_fantasy"
        else "modern sci-fi / speculative thriller (khoa học viễn tưởng / trinh thám hiện đại; văn phong sắc gọn, tự nhiên)"
    )

    specs: list[str] = []
    for i in range(count):
        c1, c2 = rng.sample(pool, 2)
        scene = rng.choice(scenes)
        tagged = rng.random() < (0.20 if row_type == "dialogue_pingpong" else 0.15)
        ap = rng.choice(addr_pairs)
        pair_str = f"{c1[0]}>{c2[0]} = {ap[0]}; {c2[0]}>{c1[0]} = {ap[1]}"
        single_str = f"{c1[0]}>{c2[0]} = {ap[0]}"
        specs.append(
            f"Item {i+1}: chars=[{c1[0]} ({c1[1]}, {c1[2]}), {c2[0]} ({c2[1]}, {c2[2]})], "
            f"scene={scene}, tagged={str(tagged).lower()}, "
            f"addr_suggestion=\"{pair_str if row_type == 'dialogue_pingpong' else single_str}\""
        )

    if row_type == "multi_paragraph":
        type_rules = """Category: multi_paragraph
- Each "source" MUST have 4 to 6 paragraphs separated by "\\n\\n", totaling 120 to 230 English words (write 25-50 vivid words per narration paragraph, plus 1-2 ultra-short beat paragraphs).
- Mix narration, 1-2 short dialogue lines, and include 1-2 ultra-short beat paragraphs (1 to 4 words, e.g. "Silence fell.", "A second chime.", "Nothing moved.").
- Keep the beat paragraph as its OWN short paragraph in Vietnamese too — DO NOT merge paragraphs, DO NOT hallucinate extra sentences, DO NOT number them.
- If tagged=true, prefix dialogue lines with [Speaker>Listener] in source only; NEVER include [A>B] in target.
- Include 1-2 English=Vietnamese glossary terms in context.terms (both must appear in source and target)."""
    elif row_type == "dialogue_pingpong":
        type_rules = """Category: dialogue_pingpong
- Each "source" MUST have 5 to 7 paragraphs separated by "\\n\\n", totaling 80 to 200 English words.
- At least 4 paragraphs MUST be alternating spoken dialogue turns between the two characters (mostly unattributed "..." lines without repeating "said" on middle turns).
- context.address MUST be bidirectional using EXACTLY the two-clause format "A>B = self1/other1; B>A = self2/other2" matching addr_suggestion.
- Every single pronoun in BOTH clauses (self1, other1, self2, other2) MUST actually appear in the Vietnamese target!
- Make each speaker consistently use THEIR own pronoun pair when speaking, even without speaker tags (when tagged=false).
- Include 1 English=Vietnamese term in context.terms (used in source and target)."""
    elif row_type == "real_previous":
        type_rules = """Category: real_previous
- Each "source" MUST have 2 to 4 paragraphs separated by "\\n\\n", totaling 70 to 190 English words.
- context.previous MUST be a SINGLE natural Vietnamese sentence (55 to 170 characters, NO newlines) representing the sentence immediately BEFORE <source>.
- Use the same characters/pronouns seamlessly in target to continue from previous.
- CRITICAL: NEVER copy or repeat the content/clauses of context.previous inside target! Translate ONLY <source>.
- Include 1-2 English=Vietnamese terms in context.terms (used in source and target)."""
    else:  # literary_c1_distractor
        type_rules = """Category: literary_c1_distractor
- Each "source" MUST have 3 to 4 paragraphs separated by "\\n\\n", totaling 120 to 210 English words of 100% pure English C1/C2 literary prose (vivid sensory verbs, atmospheric adjectives, concrete nouns like sleet, brine, vaulted rafters, frayed leather, barometer, frost-rimmed glass, ledger, cinder).
- NEVER put Vietnamese words anywhere inside "source"!
- In context.terms, list ONLY 2 to 3 REAL terms whose exact English phrase appears literally in "source", formatted "english term = cụm tiếng Việt". (Do NOT add distractors yourself; the pipeline injects them automatically.)
- Translate EVERY single English C1/C2 word naturally into Vietnamese — zero leftover English words in target!"""

    return f"""Generate {count} distinct high-quality training examples for register "{register}" ({style_desc}).

{type_rules}

Item assignments (use ONLY these exact character names, do NOT invent any extra character names):
""" + "\n".join(specs) + """

Output JSON schema:
{
  "items": [
    {
      "tagged": false,
      "context": {
        "characters": ["NameA (nam, hắn)", "NameB (nữ, nàng)"],
        "address": "NameA>NameB = tôi/cô",
        "terms": ["english term = thuật ngữ Việt"],
        "previous": "Optional single-line Vietnamese sentence (ONLY include for real_previous)"
      },
      "source": "Paragraph 1\\n\\nParagraph 2...",
      "target": "Đoạn 1\\n\\nĐoạn 2...",
      "must": ["thuật ngữ Việt"],
      "must_not": []
    }
  ]
}
Remember:
- Put all real in-source Vietnamese terms (and key address pronouns if dialogue_pingpong) in "must".
- Omit "previous" key (do NOT set to "...") unless category is real_previous.
- Ensure exact JSON escaping with "\\n\\n" between paragraphs.
- Double check ZERO leftover English words in target (except proper character names)."""


def normalize_generated_item(
    raw: dict[str, Any],
    *,
    row_id: str,
    split: str,
    row_type: str,
    register: str,
) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    ctx_in = raw.get("context") or {}
    if not isinstance(ctx_in, dict):
        return None
    ctx: dict[str, Any] = {}
    if ctx_in.get("characters"):
        ctx["characters"] = [str(c).strip() for c in ctx_in["characters"] if str(c).strip()]
    if ctx_in.get("address") and str(ctx_in["address"]).strip():
        ctx["address"] = str(ctx_in["address"]).strip()
    if ctx_in.get("terms"):
        ctx["terms"] = [str(t).strip() for t in ctx_in["terms"] if str(t).strip()]
    if row_type == "real_previous" and ctx_in.get("previous"):
        ctx["previous"] = str(ctx_in["previous"]).strip()

    src = str(raw.get("source") or "").strip()
    tgt = str(raw.get("target") or "").strip()
    tagged = bool(raw.get("tagged"))

    must_raw = raw.get("must") if isinstance(raw.get("must"), list) else []
    must_not_raw = raw.get("must_not") if isinstance(raw.get("must_not"), list) else []

    # Rebuild authoritative must / must_not from terms & address so validator & metrics stay exact
    term_pairs = extract_term_pairs(ctx.get("terms", []))
    must_list: list[str] = []
    must_not_list: list[str] = []

    if row_type == "literary_c1_distractor":
        real_terms = [(s_t, t_t) for s_t, t_t in term_pairs if _contains_whole_term(src, s_t)]
        if len(real_terms) >= 2:
            # Deterministically inject 2 guaranteed-absent distractor terms from curated pool
            existing_src = {s_t.casefold() for s_t, _ in real_terms}
            existing_tgt = {t_t.casefold() for _, t_t in real_terms}
            candidates = [
                (ds, dt)
                for ds, dt in DISTRACTOR_POOL[register]
                if ds.casefold() not in existing_src
                and dt.casefold() not in existing_tgt
                and not _contains_whole_term(src, ds)
                and not _contains_whole_term(tgt, dt)
            ]
            local_rng = random.Random(hash((row_id, src[:40])))
            local_rng.shuffle(candidates)
            injected = candidates[:2]
            combined_terms = [f"{s} = {t}" for s, t in real_terms] + [f"{ds} = {dt}" for ds, dt in injected]
            local_rng.shuffle(combined_terms)
            ctx["terms"] = combined_terms
            must_list = [t for _, t in real_terms]
            must_not_list = [dt for _, dt in injected]
        else:
            for s_t, t_t in term_pairs:
                if _contains_whole_term(src, s_t):
                    must_list.append(t_t)
                else:
                    must_not_list.append(t_t)
    else:
        for s_t, t_t in term_pairs:
            if _contains_whole_term(src, s_t):
                must_list.append(t_t)
        if row_type == "dialogue_pingpong":
            for _pair, p_self, p_other in extract_address_clauses(ctx.get("address")):
                must_list.extend([p_self, p_other])
        else:
            for item in must_raw:
                if isinstance(item, str) and item.strip():
                    must_list.append(item.strip())
            for item in must_not_raw:
                if isinstance(item, str) and item.strip():
                    must_not_list.append(item.strip())

    def dedup(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for x in items:
            key = x.strip().casefold()
            if key and key not in seen:
                seen.add(key)
                out.append(x.strip())
        return out

    return {
        "id": row_id,
        "type": row_type,
        "register": register,
        "pair_id": None,
        "tagged": tagged,
        "book": "synthetic-v2-aug",
        "split": split,
        "context": ctx,
        "source": src,
        "target": tgt,
        "must": dedup(must_list),
        "must_not": dedup(must_not_list),
    }


def export_review_csv(rows: list[dict[str, Any]], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "id", "split", "type", "register", "tagged",
        "characters", "address", "terms", "previous",
        "src_paras", "tgt_paras", "src_words",
        "source", "target", "must", "must_not",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            ctx = r.get("context") or {}
            sp = split_paragraphs(r.get("source", ""))
            tp = split_paragraphs(r.get("target", ""))
            writer.writerow({
                "id": r.get("id", ""),
                "split": r.get("split", ""),
                "type": r.get("type", ""),
                "register": r.get("register", ""),
                "tagged": r.get("tagged", False),
                "characters": " | ".join(ctx.get("characters") or []),
                "address": ctx.get("address") or "",
                "terms": " | ".join(ctx.get("terms") or []),
                "previous": ctx.get("previous") or "",
                "src_paras": len(sp),
                "tgt_paras": len(tp),
                "src_words": len(SPEAKER_TAG_RE.sub("", r.get("source", "")).split()),
                "source": r.get("source", ""),
                "target": r.get("target", ""),
                "must": " | ".join(r.get("must") or []),
                "must_not": " | ".join(r.get("must_not") or []),
            })


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--batch-size", type=int, default=3)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--max-rounds", type=int, default=25)
    parser.add_argument("--max-batches-per-round", type=int, default=16)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--dry-run-limit", type=int, default=0, help="If >0, only generate this many rows total for testing")
    args = parser.parse_args(argv)

    api_key = load_dotenv_key("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not found in environment or .env", file=sys.stderr)
        return 1

    forbidden_full, forbidden_tokens, forbidden_books, forbidden_src_prefixes = build_leakage_blocklist()
    verify_name_pools(forbidden_tokens)
    print(f"Leakage blocklist ready: {len(forbidden_full)} names, {len(forbidden_tokens)} tokens, {len(forbidden_books)} books, {len(forbidden_src_prefixes)} source prefixes")

    train_pool_tokens = {n[0].lower() for reg in TRAIN_NAME_POOL.values() for n in reg}
    val_pool_tokens = {n[0].lower() for reg in VAL_NAME_POOL.values() for n in reg}

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    accepted_rows: list[dict[str, Any]] = []
    seen_src_prefixes: set[str] = set(forbidden_src_prefixes)
    bucket_counts: Counter[tuple[str, str, str]] = Counter()
    next_idx_by_key: dict[tuple[str, str], int] = Counter()

    if RAW_JSONL.exists():
        for line in RAW_JSONL.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            accepted_rows.append(r)
            k = (r["split"], r["type"], r["register"])
            bucket_counts[k] += 1
            norm_s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", r["source"]).casefold()).strip()
            seen_src_prefixes.add(norm_s[:80])
            # Track max suffix number
            m = re.search(r"(\d+)$", r.get("id", ""))
            if m:
                pk = (r["split"], r["type"])
                next_idx_by_key[pk] = max(next_idx_by_key[pk], int(m.group(1)))

    print(f"Resumed {len(accepted_rows)} already-accepted rows from {RAW_JSONL}")
    reject_stats: Counter[str] = Counter()
    lock = threading.Lock()
    rng_global = random.Random(args.seed)

    def make_id(split: str, row_type: str) -> str:
        pk = (split, row_type)
        next_idx_by_key[pk] += 1
        prefix = "v2" if split == "train" else "v2val"
        return f"{prefix}-{TYPE_PREFIX[row_type]}-{next_idx_by_key[pk]:03d}"

    def append_row(row: dict[str, Any]) -> None:
        with RAW_JSONL.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def target_remaining() -> list[tuple[tuple[str, str, str], int]]:
        rem: list[tuple[tuple[str, str, str], int]] = []
        for key, quota in QUOTA_SPEC.items():
            need = quota - bucket_counts[key]
            if need > 0:
                rem.append((key, need))
        return rem

    total_quota = sum(QUOTA_SPEC.values())
    print(f"Target quota: {total_quota} rows (remaining: {sum(n for _, n in target_remaining())})")

    def run_task(bucket: tuple[str, str, str], req_count: int, seed: int) -> tuple[tuple[str, str, str], list[dict[str, Any]], int]:
        split, row_type, register = bucket
        local_rng = random.Random(seed)
        prompt = build_batch_prompt(split=split, row_type=row_type, register=register, count=req_count, rng=local_rng)
        try:
            time.sleep(0.6)
            raw_text = call_gemini(api_key, args.model, SYSTEM_PROMPT, prompt)
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE).strip()
            parsed = json.loads(cleaned)
            items = parsed.get("items", [])
            if not isinstance(items, list):
                return bucket, [], req_count
            return bucket, items, req_count
        except Exception as exc:
            print(f"[WARN] {bucket} req={req_count} failed: {exc}", flush=True)
            return bucket, [], req_count

    for round_no in range(1, args.max_rounds + 1):
        rem = target_remaining()
        if not rem:
            break
        if args.dry_run_limit and len(accepted_rows) >= args.dry_run_limit:
            break

        tasks: list[tuple[tuple[str, str, str], int, int]] = []
        for bucket, need in rem:
            # Request slightly more in early rounds? No, exact chunk up to batch_size
            while need > 0:
                take = min(args.batch_size, need)
                tasks.append((bucket, take, rng_global.randint(1, 10_000_000)))
                need -= take
                if len(tasks) >= args.max_batches_per_round:
                    break
            if len(tasks) >= args.max_batches_per_round:
                break

        print(f"--- Round {round_no}/{args.max_rounds}: {len(tasks)} API batches, accepted={len(accepted_rows)}/{total_quota} ---", flush=True)
        round_added = 0
        round_rejected = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = [ex.submit(run_task, b, c, s) for b, c, s in tasks]
            for fut in concurrent.futures.as_completed(futures):
                bucket, items, _req = fut.result()
                split, row_type, register = bucket
                other_tokens = val_pool_tokens if split == "train" else train_pool_tokens
                with lock:
                    for raw_item in items:
                        if bucket_counts[bucket] >= QUOTA_SPEC[bucket]:
                            break
                        if args.dry_run_limit and len(accepted_rows) >= args.dry_run_limit:
                            break
                        candidate_id = make_id(split, row_type)
                        row = normalize_generated_item(
                            raw_item,
                            row_id=candidate_id,
                            split=split,
                            row_type=row_type,
                            register=register,
                        )
                        if row is None:
                            next_idx_by_key[(split, row_type)] -= 1
                            round_rejected += 1
                            reject_stats["normalize_none"] += 1
                            continue
                        reasons = validate_row(
                            row,
                            expected_split=split,
                            expected_type=row_type,
                            expected_register=register,
                            forbidden_full_names=forbidden_full,
                            forbidden_tokens=forbidden_tokens,
                            forbidden_books=forbidden_books,
                            other_pool_tokens=other_tokens,
                            seen_source_prefixes=seen_src_prefixes,
                        )
                        if reasons:
                            next_idx_by_key[(split, row_type)] -= 1
                            round_rejected += 1
                            primary = reasons[0].split(":")[0].split(" ")[0:3]
                            reject_stats[" ".join(primary)] += 1
                            continue
                        # Accept!
                        norm_s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", row["source"]).casefold()).strip()
                        seen_src_prefixes.add(norm_s[:80])
                        accepted_rows.append(row)
                        bucket_counts[bucket] += 1
                        append_row(row)
                        round_added += 1

        print(
            f"Round {round_no} done: +{round_added} accepted, {round_rejected} rejected | total={len(accepted_rows)}/{total_quota}",
            flush=True,
        )
        if round_added == 0 and round_rejected == 0:
            print("[WARN] No items returned in entire round; stopping to avoid burn.", flush=True)
            break

    export_review_csv(accepted_rows, REVIEW_CSV)
    print(f"\nSaved {len(accepted_rows)} rows -> {RAW_JSONL}")
    print(f"Exported review CSV -> {REVIEW_CSV}")
    print("\nBucket status:")
    for key, quota in QUOTA_SPEC.items():
        print(f"  {key[0]:5s} {key[1]:22s} {key[2]:15s}: {bucket_counts[key]:2d}/{quota}")
    if reject_stats:
        print("\nTop reject reasons:")
        for reason, cnt in reject_stats.most_common(12):
            print(f"  {cnt:4d}x  {reason}")
    rem_final = target_remaining()
    if rem_final and not args.dry_run_limit:
        print(f"\nWARNING: {sum(n for _, n in rem_final)} rows still missing!")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
