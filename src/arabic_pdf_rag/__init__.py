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

__version__ = "0.2.0"
__author__ = "Mohamed Shaban"
__all__ = [
    "ArabicRAGExtractor",
    "ChunkingConfig",
    "ExtractedPage",
    "NormalizationConfig",
    "RAGChunk",
    "RTLOrientation",
    "arabic_ratio",
    "chunk_pages",
    "chunk_text",
    "detect_rtl_orientation",
    "fix_bidi_text",
    "is_visual_order_arabic",
    "normalize_arabic_text",
    "restore_logical_arabic",
]
