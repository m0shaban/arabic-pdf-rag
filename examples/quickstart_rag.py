"""Quickstart example: Extract, normalize, chunk, and retrieve from an Arabic PDF.

Usage:
    python examples/quickstart_rag.py
    python examples/quickstart_rag.py path/to/your_arabic_doc.pdf
"""

from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

from arabic_pdf_rag import ArabicRAGExtractor, RAGChunk, normalize_arabic_text

_TOKEN_RE = re.compile(r"[\u0621-\u064A]+|[A-Za-z0-9][A-Za-z0-9\-]*")


def tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(normalize_arabic_text(text))]


def rank_chunks_bm25(
    chunks: list[RAGChunk],
    query: str,
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[float, RAGChunk]]:
    """Lightweight BM25 ranker over RAG chunks (zero external dependencies)."""
    docs_tokens = [tokenize(c.text) for c in chunks]
    query_tokens = tokenize(query)
    n_docs = len(chunks)
    if n_docs == 0 or not query_tokens:
        return []

    avg_dl = sum(len(d) for d in docs_tokens) / n_docs
    df: Counter[str] = Counter()
    for tokens in docs_tokens:
        for tok in set(tokens):
            df[tok] += 1

    scored: list[tuple[float, RAGChunk]] = []
    for chunk, tokens in zip(chunks, docs_tokens, strict=False):
        tf = Counter(tokens)
        dl = len(tokens)
        score = 0.0
        for q_tok in query_tokens:
            if q_tok not in tf:
                continue
            idf = math.log((n_docs - df[q_tok] + 0.5) / (df[q_tok] + 0.5) + 1.0)
            freq = tf[q_tok]
            score += idf * (freq * (k1 + 1.0)) / (freq + k1 * (1.0 - b + b * dl / avg_dl))
        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    root = Path(__file__).resolve().parent.parent
    pdf_path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "benchmarks" / "sample_arabic_report.pdf"

    extractor = ArabicRAGExtractor(backend="pypdf", rtl_mode="auto")
    pages = extractor.extract_pdf(pdf_path)
    chunks = extractor.chunk_document(pages, chunk_size=120, overlap=25, doc_id=pdf_path.stem)

    print(f"PDF: {pdf_path.name} | Pages: {len(pages)} | Chunks: {len(chunks)}")
    print(
        f"Page 1 orientation: {pages[0].detected_orientation} "
        f"(was_reversed={pages[0].was_reversed}, arabic_ratio={pages[0].arabic_ratio})"
    )
    print("\n--- Page 1 Preview (Raw pypdf vs arabic-pdf-rag) ---")
    print("RAW  :", pages[0].raw_text.splitlines()[0][:100])
    print("CLEAN:", pages[0].clean_text.splitlines()[0][:100])

    sample_queries = [
        "ما تكلفة خادم المعالجة وقاعدة المتجهات Qdrant؟",
        "ما هي ضوابط تشفير المستندات AES-256 وهجمات حقن الأوامر؟",
        "ما الموعد النهائي لتسليم النسخة الإنتاجية الأولى؟",
    ]

    print("\n--- Arabic BM25 Retrieval Demo ---")
    for q in sample_queries:
        top_score, top_chunk = rank_chunks_bm25(chunks, q)[0]
        print(f"\nQuery : {q}")
        print(
            f"Top-1 : [{top_chunk.chunk_id}] page={top_chunk.page_number} "
            f"type={top_chunk.metadata['chunk_type']} score={top_score:.2f}"
        )
        print(f"Text  : {top_chunk.text[:180].replace(chr(10), ' | ')}...")


if __name__ == "__main__":
    main()
