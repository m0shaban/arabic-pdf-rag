"""Arabic-aware structural chunking for RAG pipelines (sentences, paragraphs, tables)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .normalizer import arabic_ratio

# Sentence boundary splitter for Arabic (؟ ؛ .) and Latin (. ! ?)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[\.!\?؟؛])\s+")

# Heuristic detector for tabular rows (markdown pipes, tabs, or multi-column separators)
_TABLE_LINE_RE = re.compile(r"(?:\|.+?\||\t|\s{3,}\S)")


@dataclass(frozen=True)
class ChunkingConfig:
    """Configuration for Arabic-aware document chunking."""

    chunk_size: int = 500
    overlap: int = 50
    respect_sentences: bool = True
    preserve_tables: bool = True

    def validate(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {self.chunk_size}")
        if self.overlap < 0:
            raise ValueError(f"overlap must be non-negative, got {self.overlap}")
        if self.overlap >= self.chunk_size:
            raise ValueError(
                f"overlap ({self.overlap}) must be strictly less than chunk_size ({self.chunk_size})"
            )


@dataclass
class RAGChunk:
    """A single RAG-ready text chunk with page and structural provenance."""

    chunk_id: str
    text: str
    page_number: int
    metadata: dict[str, Any]


def _is_table_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if "|" in stripped and stripped.count("|") >= 2:
        return True
    return "\t" in stripped


def _split_into_blocks(text: str, preserve_tables: bool) -> list[tuple[str, str]]:
    """Split page text into typed structural blocks: ('table', ...) or ('paragraph', ...)."""
    blocks: list[tuple[str, str]] = []
    current_lines: list[str] = []
    current_kind: str = "paragraph"

    def _flush() -> None:
        if current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                blocks.append((current_kind, content))
            current_lines.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            _flush()
            current_kind = "paragraph"
            continue

        line_kind = "table" if (preserve_tables and _is_table_line(raw_line)) else "paragraph"
        if current_lines and line_kind != current_kind:
            _flush()
        current_kind = line_kind
        current_lines.append(line)

    _flush()
    return blocks


def _split_table_block(table_text: str, chunk_size: int) -> list[str]:
    """Split a large table block by rows while repeating the header row across chunks."""
    rows = [r for r in table_text.splitlines() if r.strip()]
    if not rows:
        return []
    if len(table_text.split()) <= chunk_size:
        return [table_text]

    header = rows[0]
    header_words = len(header.split())
    chunks: list[str] = []
    current_rows: list[str] = [header]
    current_words = header_words

    for row in rows[1:]:
        row_words = len(row.split())
        if len(current_rows) > 1 and current_words + row_words > chunk_size:
            chunks.append("\n".join(current_rows))
            current_rows = [header, row]
            current_words = header_words + row_words
        else:
            current_rows.append(row)
            current_words += row_words

    if current_rows:
        chunks.append("\n".join(current_rows))
    return chunks


def _split_words_sliding(text: str, chunk_size: int, overlap: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    step = chunk_size - overlap
    result: list[str] = []
    for start in range(0, len(words), step):
        segment = words[start : start + chunk_size]
        if not segment:
            break
        result.append(" ".join(segment))
        if start + chunk_size >= len(words):
            break
    return result


def _split_paragraph_sentences(paragraph: str, chunk_size: int, overlap: int) -> list[str]:
    """Pack Arabic/Latin sentences into chunks <= chunk_size words with sentence-level overlap."""
    if len(paragraph.split()) <= chunk_size:
        return [paragraph]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(paragraph) if s.strip()]
    if len(sentences) <= 1:
        return _split_words_sliding(paragraph, chunk_size, overlap)

    chunks: list[str] = []
    current_sentences: list[str] = []
    current_words = 0

    for sentence in sentences:
        s_words = len(sentence.split())

        # Single sentence longer than chunk_size: flush current and slice cleanly
        if s_words > chunk_size:
            if current_sentences:
                chunks.append(" ".join(current_sentences))
                current_sentences = []
                current_words = 0
            chunks.extend(_split_words_sliding(sentence, chunk_size, overlap))
            continue

        if current_sentences and current_words + s_words > chunk_size:
            chunks.append(" ".join(current_sentences))
            # Build overlap tail from trailing sentences that fit within overlap budget
            if overlap > 0:
                overlap_sents: list[str] = []
                overlap_words = 0
                for prev in reversed(current_sentences):
                    pw = len(prev.split())
                    if overlap_words + pw <= overlap:
                        overlap_sents.insert(0, prev)
                        overlap_words += pw
                    else:
                        break
                current_sentences = overlap_sents
                current_words = overlap_words
            else:
                current_sentences = []
                current_words = 0

        current_sentences.append(sentence)
        current_words += s_words

    if current_sentences:
        chunks.append(" ".join(current_sentences))

    return chunks


def chunk_text(
    text: str,
    *,
    page_number: int = 1,
    doc_id: str = "doc",
    start_chunk_index: int = 0,
    config: ChunkingConfig | None = None,
) -> list[RAGChunk]:
    """Split a single page's normalized text into RAG-ready `RAGChunk` objects."""
    cfg = config or ChunkingConfig()
    cfg.validate()

    if not text or not text.strip():
        return []

    raw_chunks: list[tuple[str, str]] = []  # (chunk_type, chunk_text)

    if not cfg.respect_sentences and not cfg.preserve_tables:
        for seg in _split_words_sliding(text, cfg.chunk_size, cfg.overlap):
            raw_chunks.append(("text", seg))
    else:
        blocks = _split_into_blocks(text, preserve_tables=cfg.preserve_tables)

        # Merge adjacent short paragraphs up to chunk_size so we don't emit tiny fragments
        buffered_paragraphs: list[str] = []
        buffered_words = 0

        def _flush_paragraphs() -> None:
            nonlocal buffered_words
            if not buffered_paragraphs:
                return
            combined = "\n\n".join(buffered_paragraphs)
            if cfg.respect_sentences:
                for seg in _split_paragraph_sentences(combined, cfg.chunk_size, cfg.overlap):
                    raw_chunks.append(("text", seg))
            else:
                for seg in _split_words_sliding(combined, cfg.chunk_size, cfg.overlap):
                    raw_chunks.append(("text", seg))
            buffered_paragraphs.clear()
            buffered_words = 0

        for kind, content in blocks:
            if kind == "table":
                _flush_paragraphs()
                for t_seg in _split_table_block(content, cfg.chunk_size):
                    raw_chunks.append(("table", t_seg))
            else:
                w_count = len(content.split())
                if buffered_paragraphs and buffered_words + w_count > cfg.chunk_size:
                    _flush_paragraphs()
                buffered_paragraphs.append(content)
                buffered_words += w_count

        _flush_paragraphs()

    results: list[RAGChunk] = []
    chunk_idx = start_chunk_index
    for chunk_type, chunk_str in raw_chunks:
        chunk_idx += 1
        words = chunk_str.split()
        results.append(
            RAGChunk(
                chunk_id=f"{doc_id}-p{page_number}-c{chunk_idx}",
                text=chunk_str,
                page_number=page_number,
                metadata={
                    "doc_id": doc_id,
                    "source_page": page_number,
                    "chunk_index": chunk_idx,
                    "chunk_type": chunk_type,
                    "word_count": len(words),
                    "char_count": len(chunk_str),
                    "arabic_ratio": round(arabic_ratio(chunk_str), 4),
                },
            )
        )
    return results


def chunk_pages(
    pages: Sequence[Any],
    *,
    chunk_size: int = 500,
    overlap: int = 50,
    doc_id: str = "doc",
    respect_sentences: bool = True,
    preserve_tables: bool = True,
) -> list[RAGChunk]:
    """Chunk a sequence of `ExtractedPage` objects into `RAGChunk` objects."""
    cfg = ChunkingConfig(
        chunk_size=chunk_size,
        overlap=overlap,
        respect_sentences=respect_sentences,
        preserve_tables=preserve_tables,
    )
    cfg.validate()

    all_chunks: list[RAGChunk] = []
    running_idx = 0
    for page in pages:
        page_chunks = chunk_text(
            page.clean_text,
            page_number=page.page_number,
            doc_id=doc_id,
            start_chunk_index=running_idx,
            config=cfg,
        )
        running_idx += len(page_chunks)
        all_chunks.extend(page_chunks)
    return all_chunks
