"""arabic-pdf-rag: Arabic-First PDF Extraction, Logical RTL Restoration & RAG Chunking."""

from .chunker import ChunkingConfig, RAGChunk, chunk_pages, chunk_text
from .extractor import ArabicRAGExtractor, ExtractedPage
from .normalizer import (
    NormalizationConfig,
    RTLOrientation,
    arabic_ratio,
    detect_rtl_orientation,
    fix_bidi_text,
    is_visual_order_arabic,
    normalize_arabic_text,
    restore_logical_arabic,
)
from .ocr_cleaner import (
    OCRCleanConfig,
    clean_arabic_ocr_text,
    filter_ocr_noise,
    normalize_persian_arabic_variants,
    repair_arabic_ocr_spacing,
)

__version__ = "0.4.1"
__author__ = "Mohamed Shaban"
__all__ = [
    "ArabicRAGExtractor",
    "ChunkingConfig",
    "ExtractedPage",
    "NormalizationConfig",
    "OCRCleanConfig",
    "RAGChunk",
    "RTLOrientation",
    "arabic_ratio",
    "chunk_pages",
    "chunk_text",
    "clean_arabic_ocr_text",
    "detect_rtl_orientation",
    "filter_ocr_noise",
    "fix_bidi_text",
    "is_visual_order_arabic",
    "normalize_arabic_text",
    "normalize_persian_arabic_variants",
    "repair_arabic_ocr_spacing",
    "restore_logical_arabic",
]
