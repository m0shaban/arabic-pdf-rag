"""Domain-agnostic Arabic OCR text cleaning, spacing repair, and denoising utilities.

Repairs common OCR extraction defects on scanned Arabic documents without relying on
hardcoded domain dictionaries:
- Strips NUL bytes and corrupted justification/Cyrillic glyphs before RTL analysis.
- Normalizes Persian/Urdu script variants (ک -> ك, ی -> ي, ہ/ھ -> ه, ۂ/ۃ -> ة, etc.).
- Re-attaches broken Arabic definite article ('ال ') and single-letter prepositions
  ('و ال', 'ب ال', 'ف ال', 'ل ال', 'ك ال') split by PDF/OCR kerning (even before punctuation).
- Collapses OCR character stuttering (3+ identical Arabic letters -> 1) and strips
  symbol spam and isolated lowercase 1-2 char Latin debris while preserving uppercase
  technical acronyms (AI, IT, HR, ML, DB, UI, UX, ID, SA, AE, EG, QA) and URLs.
- Supports optional user-supplied ``lexical_repairs`` regex/string mappings.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from .normalizer import NormalizationConfig, normalize_arabic_text, restore_logical_arabic

_PERSIAN_TO_ARABIC_TRANS = str.maketrans(
    {
        "ک": "ك",
        "ی": "ي",
        "پ": "ب",
        "چ": "ج",
        "گ": "ك",
        "ژ": "ز",
        "ٹ": "ت",
        "ڈ": "د",
        "ڑ": "ر",
        "ں": "ن",
        "ہ": "ه",
        "ھ": "ه",
        "ۂ": "ة",
        "ۃ": "ة",
    }
)

# Corrupted justification glyphs, Cyrillic lookalikes, and dotless Arabic artifacts
_CORRUPT_GLYPHS_RE = re.compile(r"[\u0000\u066E\u066F\u0400-\u052F\u2DE0-\u2DFF\uA640-\uA69F]+")
# 3+ repeated identical Arabic letters from OCR stuttering (preserves genuine double letters like لل/مم)
_STUTTER_RE = re.compile(r"([\u0621-\u064A])\1{2,}")
_PUNCT_BOUNDARY = r"(?=[\s\.,،؛:!\?\)»\"']|$)"
_DETACHED_AL_RE = re.compile(rf"(?<!\S)ال\s+([\u0621-\u064A]{{2,}}){_PUNCT_BOUNDARY}")
_DETACHED_PREP_AL_RE = re.compile(rf"(?<!\S)([وفبلك])\s+ال([\u0621-\u064A]{{2,}}){_PUNCT_BOUNDARY}")
_DETACHED_WAW_RE = re.compile(rf"(?<!\S)و\s+([\u0621-\u064A]{{3,}}){_PUNCT_BOUNDARY}")
_SYMBOL_SPAM_RE = re.compile(r"^[;:,._~\-\\/*+=^><—§°•·¿|]{2,}$")
_JUNK_SYMBOLS: frozenset[str] = frozenset({"§", "°", "•", "·", "¿", "~", "^", "—", "¤", "¶"})
_PROTECTED_TOKEN_RE = re.compile(
    r"^(?:https?://|www\.|[A-Za-z0-9._%+-]+@|[A-Z]{2,}-\d+|\d)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class OCRCleanConfig:
    """Configuration options for ``clean_arabic_ocr_text``."""

    restore_rtl: bool = True
    normalize_persian_variants: bool = True
    repair_spacing: bool = True
    filter_noise: bool = True
    collapse_stutter: bool = True
    normalize_alef: bool = True
    normalize_teh_marbuta: bool = False
    normalize_alef_maksura: bool = False
    normalize_arabic_digits: bool = False
    remove_diacritics: bool = True


def normalize_persian_arabic_variants(text: str) -> str:
    """Map Persian/Urdu Unicode variants (ک, ی, ہ, ۃ, etc.) to standard Arabic letters."""
    if not text:
        return ""
    return text.translate(_PERSIAN_TO_ARABIC_TRANS)


def repair_arabic_ocr_spacing(text: str) -> str:
    """Re-attach Arabic ``ال`` and single-letter prefixes broken apart by OCR/PDF kerning."""
    if not text:
        return ""
    # Step 1: Attach detached 'ال ' first so 'ب ال قانون' -> 'ب القانون' -> 'بالقانون'
    out = _DETACHED_AL_RE.sub(r"ال\1", text)
    # Step 2: Attach detached preposition + 'ال' ('ب القانون' -> 'بالقانون')
    out = _DETACHED_PREP_AL_RE.sub(r"\1ال\2", out)
    # Step 3: Attach detached 'و ' before 3+ letter Arabic words ('و النظام،' -> 'والنظام،')
    out = _DETACHED_WAW_RE.sub(r"و\1", out)
    out = re.sub(r"[ \t]+", " ", out)
    return out


def filter_ocr_noise(
    text: str,
    *,
    collapse_stutter: bool = True,
    strip_isolated_latin_in_arabic_lines: bool = True,
) -> str:
    """Remove OCR glyph debris, stuttering repetitions, symbol spam, and lowercase Latin noise.

    Preserves uppercase 2-letter technical acronyms (AI, IT, HR, ML, DB, UI, UX, ID, SA, AE, EG, QA)
    and balanced parentheses.
    """
    if not text:
        return ""
    working = _CORRUPT_GLYPHS_RE.sub("", text)
    if collapse_stutter:
        working = _STUTTER_RE.sub(r"\1", working)

    cleaned_lines: list[str] = []
    for raw_line in working.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        arabic_chars = len(re.findall(r"[\u0600-\u06FF]", line))
        tokens = line.split()
        kept: list[str] = []
        for tok in tokens:
            if _SYMBOL_SPAM_RE.match(tok) or tok in _JUNK_SYMBOLS:
                continue
            stripped_word = re.sub(r"[^\w]", "", tok)
            if (
                strip_isolated_latin_in_arabic_lines
                and arabic_chars >= 4
                and not _PROTECTED_TOKEN_RE.match(tok)
                and re.fullmatch(r"[a-z]{1,2}", stripped_word)
            ):
                continue
            # Remove only empty '()' debris without breaking valid nested parens like '(النظام (2026))'
            tok_clean = tok.replace("()", "").strip()
            if tok_clean:
                kept.append(tok_clean)
        if kept:
            cleaned_lines.append(" ".join(kept))

    return "\n".join(cleaned_lines)


def clean_arabic_ocr_text(
    raw_text: str,
    *,
    config: OCRCleanConfig | None = None,
    lexical_repairs: Mapping[str, str] | None = None,
) -> str:
    """Run the complete domain-agnostic Arabic OCR cleaning pipeline."""
    if not raw_text:
        return ""
    cfg = config or OCRCleanConfig()
    # Strip NUL & Cyrillic debris BEFORE RTL orientation detection so ratios are accurate
    text = _CORRUPT_GLYPHS_RE.sub("", raw_text)

    if cfg.normalize_persian_variants:
        text = normalize_persian_arabic_variants(text)

    if cfg.restore_rtl:
        text = restore_logical_arabic(text)

    if cfg.filter_noise:
        text = filter_ocr_noise(text, collapse_stutter=cfg.collapse_stutter)

    norm_cfg = NormalizationConfig(
        remove_diacritics=cfg.remove_diacritics,
        normalize_alef=cfg.normalize_alef,
        normalize_teh_marbuta=cfg.normalize_teh_marbuta,
        normalize_alef_maksura=cfg.normalize_alef_maksura,
        normalize_arabic_digits=cfg.normalize_arabic_digits,
    )
    text = normalize_arabic_text(text, config=norm_cfg)

    if cfg.repair_spacing:
        text = repair_arabic_ocr_spacing(text)

    if lexical_repairs:
        for pattern, replacement in lexical_repairs.items():
            text = re.sub(pattern, replacement, text)

    return text.strip()
