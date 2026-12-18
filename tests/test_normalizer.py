"""Unit tests for Arabic normalization and RTL restoration."""

from __future__ import annotations

import pytest

from arabic_pdf_rag import (
    NormalizationConfig,
    arabic_ratio,
    detect_rtl_orientation,
    fix_bidi_text,
    is_visual_order_arabic,
    normalize_arabic_text,
    restore_logical_arabic,
)


def test_normalize_diacritics_tatweel_and_alef() -> None:
    raw = "مَرْحَبـــاً بِكُمْ أَهْلاً إِخْوَانِي آتٍ ٱلذَّكَاءُ"
    normalized = normalize_arabic_text(raw)
    assert normalized == "مرحبا بكم اهلا اخواني ات الذكاء"
    assert "ـ" not in normalized
    assert not any(ch in normalized for ch in ("أ", "إ", "آ", "ٱ"))


def test_normalize_optional_flags() -> None:
    raw = "الشركة الكبرى تستثمر ١٢٣٤٥ جنيهاً في 2026"
    default_out = normalize_arabic_text(raw)
    assert "الشركة" in default_out
    assert "الكبرى" in default_out
    assert "١٢٣٤٥" in default_out

    aggressive = normalize_arabic_text(
        raw,
        config=NormalizationConfig(
            normalize_teh_marbuta=True,
            normalize_alef_maksura=True,
            normalize_arabic_digits=True,
        ),
    )
    assert "الشركه" in aggressive
    assert "الكبري" in aggressive
    assert "12345" in aggressive


def test_normalize_presentation_forms_and_lam_alef() -> None:
    # Presentation Forms-B with Lam-Alef ligature (\uFEFC)
    raw = "\uFE97\uFED7\uFEAE\uFEF3\uFEAE \uFE8D\uFEFC\uFEBC\uFEC2\uFEE7\uFE8E\uFECB\uFEF2"
    normalized = normalize_arabic_text(raw)
    assert normalized == "تقرير الاصطناعي"
    assert not any("\uFE70" <= ch <= "\uFEFF" for ch in normalized)


def test_presentation_shadda_ligatures_do_not_split_words() -> None:
    # Real pypdf output for "تُطبَّق" and "تُسجَّل" containing U+FC60 (SHADDA+FATHA isolated form).
    # Raw NFKC turns U+FC60 into " َّ" (leading space), splitting words into "تطب ق".
    raw_reversed = "ﻖ\uFC60ﺑﻁُﺗ ﻝ\uFC60ﺟﺳُﺗ"
    restored = restore_logical_arabic(raw_reversed, mode="visual_words")
    cleaned = normalize_arabic_text(restored)
    assert cleaned == "تطبق تسجل"

    with_diacritics = normalize_arabic_text(
        restored, config=NormalizationConfig(remove_diacritics=False)
    )
    assert "تطب ق" not in with_diacritics
    assert len(with_diacritics.split()) == 2


def test_normalize_preserves_newlines_by_default() -> None:
    raw = "الفقرة   الأولى\r\n\r\n\r\nالفقرة\t\tالثانية"
    assert normalize_arabic_text(raw) == "الفقرة الاولى\n\nالفقرة الثانية"
    assert normalize_arabic_text(raw, preserve_newlines=False) == "الفقرة الاولى الفقرة الثانية"


def test_normalize_soft_hyphens_and_nbsp() -> None:
    raw = "بيئة\u00A0Air\u00ADGapped\u00A0لنظام\u00A0GSD\u00ADAI\u00A0\u00AD\u00A02026"
    assert normalize_arabic_text(raw) == "بيئة Air-Gapped لنظام GSD-AI - 2026"


def test_detect_and_restore_full_line_visual_arabic() -> None:
    logical = "ملخص تنفيذي: يهدف هذا التقرير إلى تقييم الأنظمة العربية والإنجليزية."
    visual = fix_bidi_text(logical)

    assert detect_rtl_orientation(visual) == "visual_line"
    assert is_visual_order_arabic(visual) is True

    restored = restore_logical_arabic(visual)
    assert normalize_arabic_text(restored) == normalize_arabic_text(logical)


def test_detect_and_restore_visual_preserves_english_phrases_and_numbers() -> None:
    logical = "يعمل نظام Valence RFQ مع نموذج OpenAI GPT-4 بسعر 12000 دولار."
    visual = fix_bidi_text(logical)

    restored = normalize_arabic_text(restore_logical_arabic(visual, force=True))
    assert "Valence RFQ" in restored
    assert "OpenAI GPT-4" in restored
    assert "12000" in restored
    assert "يعمل نظام" in restored


def test_detect_and_restore_per_word_reversed_arabic() -> None:
    # Exact pattern produced by pypdf on HarfBuzz/Word-exported Arabic PDFs
    per_word_reversed = (
        "ﺭﻳﺭﻘﺗ ﻡﻳﻳﻘﺗ ﺔﻣﻅﻧﺃ ﻉﺎﺟﺭﺗﺳﻻﺍ ﺯﺯﻌﻣﻟﺍ ءﺎﻛﺫﻟﺎﺑ ﻲﻋﺎﻧﻁﺻﻻﺍ )RAG) - 2026\n"
        "ﺹﺧﻠﻣ :ﻱﺫﻳﻔﻧﺗ ﻑﺩﻬﻳ ﺍﺫﻫ ﺭﻳﺭﻘﺗﻟﺍ ﻲﻧﻔﻟﺍ ﻰﻟﺇ ﻡﻳﻳﻘﺗ ﺓءﺎﻔﻛ ﺔﺟﻟﺎﻌﻣ ﺕﺍﺩﻧﺗﺳﻣﻟﺍ .ﺔﻳﺑﺭﻌﻟﺍ"
    )
    assert detect_rtl_orientation(per_word_reversed) == "visual_words"
    restored = normalize_arabic_text(restore_logical_arabic(per_word_reversed))
    assert "تقرير تقييم انظمة الاسترجاع المعزز بالذكاء الاصطناعي (RAG) - 2026" in restored
    assert "ملخص تنفيذي: يهدف هذا التقرير الفني الى تقييم كفاءة معالجة المستندات العربية." in restored


def test_already_logical_arabic_is_not_reversed() -> None:
    logical = "ملخص تنفيذي: يهدف هذا التقرير الفني إلى تقييم معالجة المستندات العربية."
    assert detect_rtl_orientation(logical) == "logical"
    assert is_visual_order_arabic(logical) is False
    assert restore_logical_arabic(logical) == logical


def test_arabic_ratio_and_empty_inputs() -> None:
    assert arabic_ratio("") == 0.0
    assert arabic_ratio("12345 ---") == 0.0
    assert arabic_ratio("Hello World") == 0.0
    assert arabic_ratio("مرحبا بالعالم") == pytest.approx(1.0)
    assert 0.4 < arabic_ratio("نظام RAG محلي") < 0.9

    assert normalize_arabic_text("") == ""
    assert restore_logical_arabic("") == ""
    assert fix_bidi_text("") == ""
