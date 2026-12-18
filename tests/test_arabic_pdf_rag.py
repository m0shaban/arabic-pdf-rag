"""Integration tests for ArabicRAGExtractor against real Arabic PDF fixtures."""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import pytest

from arabic_pdf_rag import ArabicRAGExtractor, ExtractedPage, RAGChunk

FIXTURES_DIR = Path(__file__).parent / "fixtures"
HARFBUZZ_PDF = FIXTURES_DIR / "sample_arabic_harfbuzz.pdf"
REPORTLAB_PDF = FIXTURES_DIR / "sample_arabic_reportlab.pdf"
HAS_PYMUPDF = importlib.util.find_spec("pymupdf") is not None


def test_extract_harfbuzz_pdf_repairs_per_word_reversal() -> None:
    assert HARFBUZZ_PDF.is_file(), f"Missing fixture: {HARFBUZZ_PDF}"
    extractor = ArabicRAGExtractor(backend="pypdf", rtl_mode="auto")
    pages = extractor.extract_pdf(HARFBUZZ_PDF)

    assert len(pages) == 2
    assert all(isinstance(p, ExtractedPage) for p in pages)
    assert pages[0].detected_orientation == "visual_words"
    assert pages[0].was_reversed is True
    assert pages[0].arabic_ratio > 0.7

    # Key Arabic terms must be searchable in logical Unicode (not reversed / Presentation Forms)
    assert "تقرير تقييم انظمة الاسترجاع المعزز بالذكاء الاصطناعي" in pages[0].clean_text
    assert "GSD-AI" in pages[0].clean_text
    assert "Air-Gapped" in pages[0].clean_text
    assert not any("\uFE70" <= ch <= "\uFEFF" for ch in pages[0].clean_text)

    # Page 2 pricing table must preserve logical column order
    assert "البند | المواصفة الفنية | التكلفة السنوية | الحالة" in pages[1].clean_text
    assert "12000 USD" in pages[1].clean_text


def test_extract_reportlab_pdf_does_not_corrupt_logical_order() -> None:
    assert REPORTLAB_PDF.is_file(), f"Missing fixture: {REPORTLAB_PDF}"
    extractor = ArabicRAGExtractor(backend="pypdf", rtl_mode="auto")
    pages = extractor.extract_pages(REPORTLAB_PDF)

    assert len(pages) == 5
    # ReportLab PDF extracts in logical Presentation Forms -> auto mode keeps logical & normalizes NFKC
    assert pages[0].was_reversed is False
    assert "تقرير تقييم انظمة الاسترجاع المعزز بالذكاء الاصطناعي" in pages[0].clean_text
    assert "ملخص تنفيذي" in pages[0].clean_text
    assert not any("\uFE70" <= ch <= "\uFEFF" for ch in pages[0].clean_text)


def test_extract_from_bytes_and_stream_and_one_step_chunk() -> None:
    pdf_bytes = HARFBUZZ_PDF.read_bytes()
    extractor = ArabicRAGExtractor()

    pages_from_bytes = extractor.extract_pdf(pdf_bytes)
    pages_from_stream = extractor.extract_pdf(io.BytesIO(pdf_bytes))
    assert pages_from_bytes[0].clean_text == pages_from_stream[0].clean_text

    chunks = extractor.extract_and_chunk(HARFBUZZ_PDF, chunk_size=40, overlap=10)
    assert len(chunks) >= 2
    assert all(isinstance(c, RAGChunk) for c in chunks)
    assert chunks[0].chunk_id.startswith("sample_arabic_harfbuzz-p1-")
    assert any(c.metadata["chunk_type"] == "table" for c in chunks)


@pytest.mark.skipif(not HAS_PYMUPDF, reason="pymupdf optional extra not installed")
def test_extract_with_pymupdf_backend() -> None:
    extractor = ArabicRAGExtractor(backend="pymupdf", rtl_mode="auto")
    pages = extractor.extract_pdf(HARFBUZZ_PDF)

    assert len(pages) == 2
    assert pages[0].backend == "pymupdf"
    assert pages[0].was_reversed is False
    assert "تقرير تقييم انظمة الاسترجاع" in pages[0].clean_text


def test_error_handling_for_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="rtl_mode"):
        ArabicRAGExtractor(rtl_mode="invalid")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="backend"):
        ArabicRAGExtractor(backend="unknown")  # type: ignore[arg-type]

    extractor = ArabicRAGExtractor()
    with pytest.raises(FileNotFoundError):
        extractor.extract_pdf("non_existent_arabic_file.pdf")
