"""Tests for domain-agnostic Arabic OCR cleaning, spacing repair, and denoising."""

from __future__ import annotations

from arabic_pdf_rag.mcp_server import handle_jsonrpc_message
from arabic_pdf_rag.ocr_cleaner import (
    OCRCleanConfig,
    clean_arabic_ocr_text,
    filter_ocr_noise,
    normalize_persian_arabic_variants,
    repair_arabic_ocr_spacing,
)


def test_normalize_persian_and_urdu_variants() -> None:
    raw = "کتاب فنی یمین ہدف ادارۃ"
    cleaned = normalize_persian_arabic_variants(raw)
    assert cleaned == "كتاب فني يمين هدف ادارة"


def test_repair_arabic_ocr_spacing() -> None:
    raw = "تم اعتماد ال تقرير، و المشروع ب ال نظام الجديد ف التعاقد."
    fixed = repair_arabic_ocr_spacing(raw)
    assert "التقرير،" in fixed
    assert "والمشروع" in fixed
    assert "بالنظام" in fixed
    assert "فالتعاقد." in fixed


def test_filter_ocr_noise_and_stuttering() -> None:
    raw = "المديرررر العام (AI) و HR و IT |||| ly معتمد (النظام (2026)) === https://nisronix.com/v2 §§"
    cleaned = filter_ocr_noise(raw)
    assert "المدير العام" in cleaned
    assert "(AI)" in cleaned
    assert "HR" in cleaned
    assert "IT" in cleaned
    assert "(النظام (2026))" in cleaned
    assert "||||" not in cleaned
    assert "ly" not in cleaned.split()
    assert "https://nisronix.com/v2" in cleaned


def test_clean_arabic_ocr_text_pipeline_and_custom_repairs() -> None:
    raw = "کتاب ال حساباتتتت ||| pe مرفق رقم ٢٠٢٦\x00"
    cleaned = clean_arabic_ocr_text(
        raw,
        config=OCRCleanConfig(normalize_arabic_digits=True),
        lexical_repairs={r"\bالحسابات\b": "الحسابات المالية"},
    )
    assert "كتاب" in cleaned
    assert "الحسابات المالية" in cleaned
    assert "2026" in cleaned
    assert "\x00" not in cleaned


def test_mcp_clean_arabic_ocr_text_tool() -> None:
    resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "clean_arabic_ocr_text",
                "arguments": {"text": "ال تقريررر ||| ly جاهز"},
            },
        }
    )
    assert resp is not None
    assert resp["result"]["isError"] is False
    assert "التقرير" in resp["result"]["content"][0]["text"]
