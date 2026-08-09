import pytest
from arabic_pdf_rag.normalizer import normalize_arabic_text, fix_bidi_text
from arabic_pdf_rag.extractor import ArabicRAGExtractor, ExtractedPage, RAGChunk

def test_normalize_arabic_text():
    raw = "مَرْحَبـاً بِكُمْ أهلاً"
    normalized = normalize_arabic_text(raw)
    assert "ـ" not in normalized
    assert "أ" not in normalized or "ا" in normalized
    assert len(normalized) > 0

def test_empty_string():
    assert normalize_arabic_text("") == ""
    assert fix_bidi_text("") == ""

def test_extractor_init():
    extractor = ArabicRAGExtractor(reshape_bidi=True)
    assert extractor is not None
