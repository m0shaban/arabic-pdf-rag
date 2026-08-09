"""
arabic-pdf-rag: Arabic-First PDF Extraction, RTL Normalization & Table Chunking Engine for RAG Systems.
Author: Mohamed Shaban (msalatmani@gmail.com)
"""

from .extractor import ArabicRAGExtractor, ExtractedPage, RAGChunk
from .normalizer import normalize_arabic_text, fix_bidi_text

__version__ = "0.1.0"
__author__ = "Mohamed Shaban"
__all__ = ["ArabicRAGExtractor", "ExtractedPage", "RAGChunk", "normalize_arabic_text", "fix_bidi_text"]
