"""Arabic text normalization and logical RTL restoration for RAG pipelines."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    HAS_RESHAPER = True
except ImportError:  # pragma: no cover - optional fallback
    HAS_RESHAPER = False

RTLOrientation = Literal["logical", "visual_words", "visual_line"]

# Arabic Unicode ranges (base + Presentation Forms A & B)
_ARABIC_LETTER_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D3\uFB50-\uFDFF\uFE70-\uFEFF]")
_ARABIC_PRESENTATION_B_RE = re.compile(r"[\uFE70-\uFEFF]")

# Full Arabic diacritics: Harakat (064B-065F), Dagger Alef (0670), Quranic marks (06D6-06ED)
_HARAKAT_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")

# Tatweel / Kashida
_TATWEEL_RE = re.compile(r"\u0640+")

# Zero-width & directional formatting control characters that break search/tokenization
_BIDI_CONTROL_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")

# Alef variations (including Alef Wasla)
_ALEF_RE = re.compile(r"[أإآٱ]")

# Presentation Forms-A/B diacritic ligatures decompose under NFKC into a leading ASCII SPACE
# followed by combining marks (splitting words like "تُطبَّق" into "تطب ق"). Map them to pure
# combining diacritics BEFORE NFKC so words never split mid-word.
_PRESENTATION_DIACRITIC_MAP = str.maketrans(
    {
        "\uFC5E": "\u064C\u0651",  # SHADDA + DAMMATAN
        "\uFC5F": "\u064D\u0651",  # SHADDA + KASRATAN
        "\uFC60": "\u064E\u0651",  # SHADDA + FATHA
        "\uFC61": "\u064F\u0651",  # SHADDA + DAMMA
        "\uFC62": "\u0650\u0651",  # SHADDA + KASRA
        "\uFC63": "\u0651\u0670",  # SHADDA + SUPERSCRIPT ALEF
        "\uFE70": "\u064B",  # FATHATAN ISOLATED
        "\uFE71": "\u064B",  # FATHATAN MEDIAL
        "\uFE72": "\u064C",  # DAMMATAN ISOLATED
        "\uFE74": "\u064D",  # KASRATAN ISOLATED
        "\uFE76": "\u064E",  # FATHA ISOLATED
        "\uFE77": "\u064E",  # FATHA MEDIAL
        "\uFE78": "\u064F",  # DAMMA ISOLATED
        "\uFE79": "\u064F",  # DAMMA MEDIAL
        "\uFE7A": "\u0650",  # KASRA ISOLATED
        "\uFE7B": "\u0650",  # KASRA MEDIAL
        "\uFE7C": "\u0651",  # SHADDA ISOLATED
        "\uFE7D": "\u0651",  # SHADDA MEDIAL
        "\uFE7E": "\u0652",  # SUKUN ISOLATED
        "\uFE7F": "\u0652",  # SUKUN MEDIAL
    }
)

# Lam-Alef presentation ligatures (kept atomic during character reversal, expanded after)
_LAM_ALEF_MAP = str.maketrans(
    {
        "\uFEF5": "لآ",
        "\uFEF6": "لآ",
        "\uFEF7": "لأ",
        "\uFEF8": "لأ",
        "\uFEF9": "لإ",
        "\uFEFA": "لإ",
        "\uFEFB": "لا",
        "\uFEFC": "لا",
    }
)


def _canonicalize_arabic_forms(text: str) -> str:
    """Convert Arabic Presentation Forms & ligatures to base Unicode without NFKC space splits."""
    text = text.translate(_PRESENTATION_DIACRITIC_MAP).translate(_LAM_ALEF_MAP)
    return unicodedata.normalize("NFKC", text)

# Eastern Arabic-Indic (٠-٩) & Persian (۰-۹) digits to Western ASCII digits
_DIGIT_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# Multi-word LTR spans (English phrases, numbers with units, URLs, codes)
_LTR_RUN_RE = re.compile(
    r"[A-Za-z0-9%$€£]+(?:(?:[._:/+\-,]|[ \t]+)[A-Za-z0-9%$€£]+)*"
)

# Arabic head-initial function words (prepositions, demonstratives, particles)
# Used to distinguish per-word reversal (logical word order) from full-line visual reversal
_ARABIC_HEAD_WORDS = frozenset(
    {
        "في",
        "من",
        "على",
        "الى",
        "إلى",
        "عن",
        "مع",
        "داخل",
        "مثل",
        "حول",
        "عبر",
        "بين",
        "خلال",
        "ضمن",
        "دون",
        "بدون",
        "بعد",
        "قبل",
        "عند",
        "هذا",
        "هذه",
        "ذلك",
        "تلك",
        "التي",
        "الذي",
        "الذين",
        "غير",
        "كل",
        "جميع",
        "بعض",
        "يجب",
        "يهدف",
        "يتم",
        "لا",
        "لم",
        "لن",
    }
)

_MIRROR_DELIMITERS = str.maketrans("()[]{}<>«»", ")(][}{><»«")


@dataclass(frozen=True)
class NormalizationConfig:
    """Configuration for logical Arabic text normalization in RAG pipelines."""

    remove_diacritics: bool = True
    remove_tatweel: bool = True
    normalize_alef: bool = True
    normalize_teh_marbuta: bool = False
    normalize_alef_maksura: bool = False
    normalize_arabic_digits: bool = False
    strip_bidi_controls: bool = True
    preserve_newlines: bool = True


def arabic_ratio(text: str) -> float:
    """Return the fraction of alphabetic characters in `text` that are Arabic."""
    if not text:
        return 0.0
    alpha_count = sum(1 for ch in text if ch.isalpha())
    if alpha_count == 0:
        return 0.0
    arabic_count = len(_ARABIC_LETTER_RE.findall(text))
    return arabic_count / alpha_count


def _clean_soft_hyphens(text: str) -> str:
    """Normalize PDF soft hyphens (U+00AD) and non-breaking spaces (U+00A0)."""
    # Replace non-breaking spaces with regular spaces
    text = text.replace("\u00A0", " ")
    # Between ASCII letters/digits or surrounded by spaces, U+00AD usually represents '-'
    text = re.sub(r"(?<=[A-Za-z0-9])\u00AD(?=[A-Za-z0-9])", "-", text)
    text = re.sub(r"(?<=\s)\u00AD(?=\s)", "-", text)
    # Remove any remaining invisible soft hyphens inside Arabic/other words
    return text.replace("\u00AD", "")


def _presentation_form_direction_score(text: str) -> int:
    """Detect glyph direction from Arabic Presentation Forms-B contextual forms.

    Returns:
        Positive score when tokens exhibit reversed character order (FINAL forms
        precede INITIAL/MEDIAL forms), negative score when already logical, or 0.
    """
    score = 0
    for token in text.split():
        forms = []
        for ch in token:
            if "\uFE70" <= ch <= "\uFEFF":
                name = unicodedata.name(ch, "")
                if "FINAL FORM" in name:
                    forms.append("F")
                elif "INITIAL FORM" in name:
                    forms.append("I")
                elif "MEDIAL FORM" in name:
                    forms.append("M")
        if len(forms) < 2:
            continue
        if forms[0] == "F" and forms[-1] in ("I", "M"):
            score += 2
        elif forms[0] in ("I", "M") and forms[-1] == "F":
            score -= 2
        elif forms[0] == "F" and "M" in forms[1:]:
            score += 1
        elif forms[-1] == "F" and "M" in forms[:-1]:
            score -= 1
    return score


def _morphological_reversal_score(text: str) -> int:
    """Heuristic score for reversed base-Unicode Arabic characters.

    Positive score indicates characters are reversed; negative indicates logical order.
    """
    normalized = _canonicalize_arabic_forms(text)
    normalized = _HARAKAT_RE.sub("", normalized)
    words = re.findall(r"[\u0621-\u064A]{3,}", normalized)
    if not words:
        return 0

    reversed_signals = 0
    logical_signals = 0

    for word in words:
        if word.startswith("ة"):
            reversed_signals += 3
        elif word.endswith("ة"):
            logical_signals += 3

        if word.startswith("ال") and len(word) >= 4:
            logical_signals += 2
        if word.endswith("لا") and len(word) >= 4 and not word.startswith("ال"):
            reversed_signals += 2

        if word.startswith("ى"):
            reversed_signals += 2
        elif word.endswith("ى"):
            logical_signals += 1

    return reversed_signals - logical_signals


def _has_reversed_arabic_chars(text: str) -> bool:
    if not text or arabic_ratio(text) < 0.15:
        return False

    if _ARABIC_PRESENTATION_B_RE.search(text):
        pf_score = _presentation_form_direction_score(text)
        if pf_score > 0:
            return True
        if pf_score < 0:
            return False

    return _morphological_reversal_score(text) >= 3


def _reverse_arabic_token(token: str) -> str:
    """Reverse characters inside a single Arabic token while keeping LTR runs intact."""
    if not _ARABIC_LETTER_RE.search(token):
        return token
    # If token mixes Arabic + ASCII/digits (rare, e.g. glued punctuation), reverse Arabic
    # and swap mirrored brackets cleanly
    if not re.search(r"[A-Za-z0-9]", token):
        return token[::-1].translate(_MIRROR_DELIMITERS)
    return _reverse_visual_line_to_logical(token)


def _reverse_words_only_line(line: str) -> str:
    """Fix per-word reversed Arabic lines where word order is already logical."""
    if not line.strip():
        return line
    tokens = line.split(" ")
    fixed = [_reverse_arabic_token(tok) for tok in tokens]
    result = " ".join(fixed)
    # Fix mirrored paired brackets around Latin/number tokens like ")Air-Gapped(" -> "(Air-Gapped)"
    result = re.sub(r"\)([A-Za-z0-9][A-Za-z0-9 &._\-/+]*)\(", r"(\1)", result)
    result = re.sub(r"\)([A-Za-z0-9][A-Za-z0-9 &._\-/+]*)\)", r"(\1)", result)
    return result


def _reverse_visual_line_to_logical(line: str) -> str:
    """Convert a full visually ordered (LTR-stored) Arabic line back to logical order."""
    if not line.strip():
        return line

    placeholders: dict[str, str] = {}

    def _stash_ltr(match: re.Match[str]) -> str:
        key = f"\uE000{len(placeholders)}\uE001"
        placeholders[key] = match.group(0)
        return key

    stashed = _LTR_RUN_RE.sub(_stash_ltr, line)
    reversed_chars = stashed[::-1]
    for key, original in placeholders.items():
        reversed_chars = reversed_chars.replace(key[::-1], original)

    return reversed_chars.translate(_MIRROR_DELIMITERS)


def _score_word_order(text: str) -> int:
    """Score how well Arabic word order matches natural RTL syntax (higher = more logical)."""
    normalized = _canonicalize_arabic_forms(text)
    normalized = _HARAKAT_RE.sub("", normalized)
    score = 0
    for line in normalized.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        tokens = stripped.split()

        # 1. Sentence-ending punctuation: logical lines end with .!?؟; reversed lines put it at start/token 0
        if stripped[-1] in ".!؟?":
            score += 3
        if stripped[0] in ".!؟?":
            score -= 3
        if len(tokens) >= 3 and tokens[0][-1] in ".!؟?" and stripped[-1] not in ".!؟?":
            score -= 4

        # 2. Parentheses orientation: "(text)" is valid; ")text(" indicates wrong word/line reversal
        score += 4 * len(re.findall(r"\([^()]{2,}\)", stripped))
        score -= 4 * len(re.findall(r"\)[^()]{2,}\(", stripped))

        # 3. Label colon: "ملخص تنفيذي: يهدف..." has colon in first half; reversed puts it near end
        if ":" in stripped and len(tokens) >= 3:
            colon_idx = stripped.find(":")
            if colon_idx < len(stripped) * 0.55 and re.search(r"[\u0621-\u064A]:", stripped):
                score += 3
            elif colon_idx > len(stripped) * 0.55:
                score -= 3

        words = re.findall(r"[\u0621-\u064A]+", stripped)
        for idx, word in enumerate(words):
            norm_w = _ALEF_RE.sub("ا", word)
            if norm_w in _ARABIC_HEAD_WORDS:
                if idx + 1 < len(words):
                    score += 2
                if idx == len(words) - 1 and len(words) >= 2:
                    score -= 2
                if idx + 1 < len(words) and words[idx + 1].startswith("ال"):
                    score += 3
                if idx > 0 and words[idx - 1].startswith("ال"):
                    score -= 1

            # Arabic Idafa (construct state): indefinite noun before definite "ال..."
            if (
                idx + 1 < len(words)
                and len(word) >= 3
                and not word.startswith(("ال", "وال"))
                and words[idx + 1].startswith("ال")
                and len(words[idx + 1]) >= 4
            ):
                score += 1

            # Coordinated definite pair: "العربية والانجليزية", "السحابية والمحلية"
            if word.startswith("وال") and len(word) >= 5:
                if idx > 0 and words[idx - 1].startswith("ال"):
                    score += 4
                elif idx + 1 < len(words) and words[idx + 1].startswith("ال"):
                    score -= 4
                elif idx == 0 and len(words) >= 3:
                    score -= 3
    return score


def detect_rtl_orientation(text: str) -> RTLOrientation:
    """Detect the RTL storage orientation of raw PDF Arabic text.

    Returns:
        - `"logical"`: Characters and words are already in logical reading order.
        - `"visual_words"`: Words are in logical order, but characters inside each
          Arabic word are reversed (common with `pypdf` on HarfBuzz/Word PDFs).
        - `"visual_line"`: Entire lines (both words and characters) are stored in
          visual left-to-right order (common with legacy/ReportLab visual streams).
    """
    if not _has_reversed_arabic_chars(text):
        return "logical"

    cleaned_in = _clean_soft_hyphens(text)
    cand_words = "\n".join(_reverse_words_only_line(ln) for ln in cleaned_in.splitlines())
    cand_line = "\n".join(_reverse_visual_line_to_logical(ln) for ln in cleaned_in.splitlines())

    words_score = _score_word_order(cand_words)
    line_score = _score_word_order(cand_line)

    if words_score > line_score:
        return "visual_words"
    return "visual_line"


def is_visual_order_arabic(text: str) -> bool:
    """Return True if `text` has reversed Arabic characters (either per-word or full-line)."""
    return detect_rtl_orientation(text) != "logical"


def restore_logical_arabic(
    text: str,
    *,
    force: bool = False,
    mode: RTLOrientation | None = None,
) -> str:
    """Restore logical RTL reading order and canonical Unicode from PDF Arabic text.

    Args:
        text: Raw text extracted from a PDF page or fragment.
        force: If True (and `mode` is None), force full-line visual-to-logical reversal.
        mode: Explicit orientation (`"logical"`, `"visual_words"`, or `"visual_line"`).
            When None, orientation is auto-detected unless `force=True`.

    Returns:
        Logical-order Arabic text in canonical Unicode (NFKC).
    """
    if not text:
        return ""

    prepared = _clean_soft_hyphens(text)
    if mode is not None:
        orientation: RTLOrientation = mode
    elif force:
        orientation = "visual_line"
    else:
        orientation = detect_rtl_orientation(prepared)

    restored_lines = []
    for raw_line in prepared.splitlines():
        line = raw_line
        if orientation == "visual_line" and _ARABIC_LETTER_RE.search(line):
            line = _reverse_visual_line_to_logical(line)
        elif orientation == "visual_words" and _ARABIC_LETTER_RE.search(line):
            line = _reverse_words_only_line(line)

        # Expand Lam-Alef & presentation diacritics AFTER reversal (no NFKC mid-word spaces)
        line = _canonicalize_arabic_forms(line)
        restored_lines.append(line)

    return "\n".join(restored_lines)


def normalize_arabic_text(
    text: str,
    config: NormalizationConfig | None = None,
    *,
    preserve_newlines: bool | None = None,
) -> str:
    """Clean and normalize Arabic text into canonical logical Unicode for RAG."""
    if not text:
        return ""

    cfg = config or NormalizationConfig()
    keep_newlines = cfg.preserve_newlines if preserve_newlines is None else preserve_newlines

    cleaned = _clean_soft_hyphens(text)
    cleaned = _canonicalize_arabic_forms(cleaned)

    if cfg.strip_bidi_controls:
        cleaned = _BIDI_CONTROL_RE.sub("", cleaned)

    if cfg.remove_tatweel:
        cleaned = _TATWEEL_RE.sub("", cleaned)

    if cfg.remove_diacritics:
        cleaned = _HARAKAT_RE.sub("", cleaned)

    if cfg.normalize_alef:
        cleaned = _ALEF_RE.sub("ا", cleaned)

    if cfg.normalize_teh_marbuta:
        cleaned = cleaned.replace("ة", "ه")

    if cfg.normalize_alef_maksura:
        cleaned = cleaned.replace("ى", "ي")

    if cfg.normalize_arabic_digits:
        cleaned = cleaned.translate(_DIGIT_MAP)

    if keep_newlines:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.split("\n")]
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    else:
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

    return cleaned


def fix_bidi_text(text: str) -> str:
    """Reshape logical Arabic text for visual-only renderers (e.g. Pillow/ReportLab).

    Note:
        Do NOT apply this to text intended for RAG embeddings or BM25 search;
        visual reshaping converts letters to Presentation Forms-B and reverses
        character order. Use `restore_logical_arabic()` and `normalize_arabic_text()`
        for RAG pipelines.
    """
    if not text:
        return ""
    if HAS_RESHAPER:
        try:
            reshaped_text = arabic_reshaper.reshape(text)
            return str(get_display(reshaped_text))
        except Exception:
            return text
    return text
