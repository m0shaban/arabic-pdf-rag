"""Arabic-first PDF extraction engine for RAG pipelines."""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Literal, Union

import pypdf

from .chunker import ChunkingConfig, RAGChunk, chunk_pages
from .normalizer import (
    NormalizationConfig,
    RTLOrientation,
    arabic_ratio,
    detect_rtl_orientation,
    fix_bidi_text,
    normalize_arabic_text,
    restore_logical_arabic,
)

PDFSource = Union[str, Path, bytes, BinaryIO]
RTLMode = Literal["auto", "logical", "visual", "visual_words"]
ExtractorBackend = Literal["pypdf", "pymupdf"]


@dataclass
class ExtractedPage:
    """Extracted and normalized content of a single PDF page."""

    page_number: int
    raw_text: str
    clean_text: str
    was_reversed: bool = False
    detected_orientation: RTLOrientation = "logical"
    arabic_ratio: float = 0.0
    backend: str = "pypdf"


class ArabicRAGExtractor:
    """Arabic-First PDF Extractor & Chunker for RAG Pipelines.

    Extracts text from Arabic and bilingual PDFs, automatically detects and
    repairs reversed RTL text streams (both per-word reversed PDFs and full-line
    visual PDFs, including Arabic Presentation Forms-B), normalizes Unicode for
    embeddings and BM25 retrieval, and produces sentence/table-aware RAG chunks.
    """

    def __init__(
        self,
        *,
        rtl_mode: RTLMode = "auto",
        backend: ExtractorBackend = "pypdf",
        normalizer_config: NormalizationConfig | None = None,
        reshape_bidi: bool = False,
    ) -> None:
        if rtl_mode not in ("auto", "logical", "visual", "visual_words"):
            raise ValueError(f"Unsupported rtl_mode: {rtl_mode!r}")
        if backend not in ("pypdf", "pymupdf"):
            raise ValueError(f"Unsupported backend: {backend!r}")

        self.rtl_mode: RTLMode = rtl_mode
        self.backend: ExtractorBackend = backend
        self.normalizer_config: NormalizationConfig = normalizer_config or NormalizationConfig()
        # Opt-in visual display reshaping only; False by default so RAG text stays logical
        self.reshape_bidi: bool = reshape_bidi

    def _extract_raw_pages_pypdf(self, pdf_source: PDFSource) -> list[str]:
        if isinstance(pdf_source, (str, Path)):
            path = Path(pdf_source)
            if not path.is_file():
                raise FileNotFoundError(f"PDF file not found: {path}")
            reader = pypdf.PdfReader(str(path))
        elif isinstance(pdf_source, bytes):
            reader = pypdf.PdfReader(io.BytesIO(pdf_source))
        else:
            reader = pypdf.PdfReader(pdf_source)

        return [(page.extract_text() or "") for page in reader.pages]

    def _extract_raw_pages_pymupdf(self, pdf_source: PDFSource) -> list[str]:
        try:
            import pymupdf  # type: ignore[import-not-found]
        except ImportError:
            try:
                import fitz as pymupdf  # type: ignore[import-not-found,no-redef]
            except ImportError as exc:
                raise ImportError(
                    "PyMuPDF backend requires 'pymupdf'. Install with: pip install arabic-pdf-rag[pymupdf]"
                ) from exc

        if isinstance(pdf_source, (str, Path)):
            path = Path(pdf_source)
            if not path.is_file():
                raise FileNotFoundError(f"PDF file not found: {path}")
            doc = pymupdf.open(str(path))
        elif isinstance(pdf_source, bytes):
            doc = pymupdf.open(stream=pdf_source, filetype="pdf")
        else:
            data = pdf_source.read()
            doc = pymupdf.open(stream=data, filetype="pdf")

        try:
            return [str(doc.load_page(i).get_text("text") or "") for i in range(len(doc))]
        finally:
            doc.close()

    def _process_raw_text(self, raw_text: str) -> tuple[str, bool, RTLOrientation]:
        if not raw_text:
            return "", False, "logical"

        orientation: RTLOrientation
        if self.rtl_mode == "visual":
            orientation = "visual_line"
        elif self.rtl_mode == "visual_words":
            orientation = "visual_words"
        elif self.rtl_mode == "logical":
            orientation = "logical"
        else:
            orientation = detect_rtl_orientation(raw_text)

        was_reversed = orientation != "logical"
        working = restore_logical_arabic(raw_text, mode=orientation)
        clean = normalize_arabic_text(working, config=self.normalizer_config)
        if self.reshape_bidi:
            clean = fix_bidi_text(clean)

        return clean, was_reversed, orientation

    def extract_pdf(self, pdf_path: PDFSource) -> list[ExtractedPage]:
        """Extract and normalize all pages from a PDF path, bytes, or binary stream."""
        if self.backend == "pymupdf":
            raw_pages = self._extract_raw_pages_pymupdf(pdf_path)
        else:
            raw_pages = self._extract_raw_pages_pypdf(pdf_path)

        pages: list[ExtractedPage] = []
        for idx, raw in enumerate(raw_pages, start=1):
            clean, was_reversed, orientation = self._process_raw_text(raw)
            pages.append(
                ExtractedPage(
                    page_number=idx,
                    raw_text=raw,
                    clean_text=clean,
                    was_reversed=was_reversed,
                    detected_orientation=orientation,
                    arabic_ratio=round(arabic_ratio(clean), 4),
                    backend=self.backend,
                )
            )
        return pages

    def extract_pages(self, pdf_source: PDFSource) -> list[ExtractedPage]:
        """Alias for `extract_pdf()`."""
        return self.extract_pdf(pdf_source)

    def chunk_document(
        self,
        pages: Sequence[ExtractedPage],
        chunk_size: int = 500,
        overlap: int = 50,
        *,
        doc_id: str = "doc",
        respect_sentences: bool = True,
        preserve_tables: bool = True,
    ) -> list[RAGChunk]:
        """Split extracted pages into Arabic-aware, metadata-rich `RAGChunk` objects."""
        return chunk_pages(
            pages,
            chunk_size=chunk_size,
            overlap=overlap,
            doc_id=doc_id,
            respect_sentences=respect_sentences,
            preserve_tables=preserve_tables,
        )

    def extract_and_chunk(
        self,
        pdf_source: PDFSource,
        *,
        doc_id: str | None = None,
        chunk_size: int = 500,
        overlap: int = 50,
        respect_sentences: bool = True,
        preserve_tables: bool = True,
    ) -> list[RAGChunk]:
        """One-step helper: extract PDF pages and return RAG-ready chunks."""
        resolved_doc_id = doc_id
        if resolved_doc_id is None:
            resolved_doc_id = Path(pdf_source).stem if isinstance(pdf_source, (str, Path)) else "doc"

        pages = self.extract_pdf(pdf_source)
        return self.chunk_document(
            pages,
            chunk_size=chunk_size,
            overlap=overlap,
            doc_id=resolved_doc_id,
            respect_sentences=respect_sentences,
            preserve_tables=preserve_tables,
        )


__all__ = [
    "ArabicRAGExtractor",
    "ChunkingConfig",
    "ExtractedPage",
    "ExtractorBackend",
    "PDFSource",
    "RAGChunk",
    "RTLMode",
]
