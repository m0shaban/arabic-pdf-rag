"""Unit tests for Arabic-aware structural chunking."""

from __future__ import annotations

import pytest

from arabic_pdf_rag import ChunkingConfig, ExtractedPage, chunk_pages, chunk_text


def test_sentence_aware_arabic_chunking_with_overlap() -> None:
    text = (
        "تعتمد أنظمة الاسترجاع الذكية على دقة معالجة النص العربي قبل الفهرسة. "
        "هل يؤثر التقطيع العشوائي على جودة الإجابات؟ "
        "نعم؛ لأن قطع الجملة في المنتصف يفقد المعنى الدلالي المطلوب! "
        "لذلك نحافظ على حدود الجمل العربية مع تداخل ذكي بين الشرائح."
    )
    chunks = chunk_text(
        text,
        page_number=1,
        doc_id="rfq",
        config=ChunkingConfig(chunk_size=22, overlap=8, respect_sentences=True),
    )
    assert len(chunks) >= 2
    assert chunks[0].chunk_id == "rfq-p1-c1"
    assert chunks[0].metadata["doc_id"] == "rfq"
    assert chunks[0].metadata["chunk_type"] == "text"
    assert chunks[0].metadata["arabic_ratio"] > 0.9
    # Sentence boundaries should not be torn mid-word; overlap should carry trailing sentence
    assert chunks[0].text.endswith((".", "؟", "!", "؛"))


def test_table_block_preserved_and_repeats_header_when_split() -> None:
    text = "\n".join(
        [
            "مقدمة عن جدول التسعير الفني للمشروع.",
            "",
            "البند | المواصفة | السعر | الحالة",
            "خادم | معالج رسومي محلي | 12000 | معتمد",
            "تخزين | قاعدة متجهات Qdrant محلية | 1800 | معتمد",
            "استخراج | حزمة arabic-pdf-rag مفتوحة | 0 | جاهز",
            "توجيه | موزع نماذج متعدد المزودين | 600 | اختبار",
        ]
    )
    chunks = chunk_text(
        text,
        page_number=2,
        doc_id="pricing",
        config=ChunkingConfig(chunk_size=20, overlap=4, preserve_tables=True),
    )
    table_chunks = [c for c in chunks if c.metadata["chunk_type"] == "table"]
    assert len(table_chunks) >= 2
    # Every split table chunk should retain the table header row
    for tc in table_chunks:
        assert tc.text.startswith("البند | المواصفة | السعر | الحالة")


def test_chunk_config_validation() -> None:
    with pytest.raises(ValueError, match="chunk_size"):
        ChunkingConfig(chunk_size=0, overlap=0).validate()
    with pytest.raises(ValueError, match="overlap"):
        ChunkingConfig(chunk_size=100, overlap=-1).validate()
    with pytest.raises(ValueError, match="strictly less"):
        ChunkingConfig(chunk_size=50, overlap=50).validate()


def test_chunk_pages_skips_empty_pages_and_tracks_indices() -> None:
    pages = [
        ExtractedPage(page_number=1, raw_text="", clean_text=""),
        ExtractedPage(page_number=2, raw_text="نص عربي سليم", clean_text="نص عربي سليم"),
        ExtractedPage(page_number=3, raw_text="   ", clean_text="   "),
        ExtractedPage(page_number=4, raw_text="صفحة ختامية", clean_text="صفحة ختامية"),
    ]
    chunks = chunk_pages(pages, chunk_size=50, overlap=10, doc_id="gsd")
    assert len(chunks) == 2
    assert chunks[0].chunk_id == "gsd-p2-c1"
    assert chunks[0].page_number == 2
    assert chunks[1].chunk_id == "gsd-p4-c2"
    assert chunks[1].page_number == 4
