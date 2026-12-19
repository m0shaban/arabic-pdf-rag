"""Reproducible Arabic PDF RAG benchmark (real PDFs, real retrieval & latency metrics).

Measures:
1. Retrieval Hit@1 accuracy on 10 Arabic domain queries across a real 5-page PDF.
2. Exact Arabic term recovery rate (checking 15 Arabic ground-truth terms).
3. Remaining Arabic Presentation Forms-B codepoints (corrupted glyphs).
4. Extraction + normalization + chunking median latency (ms/doc and pages/sec).

Usage:
    python benchmarks/run_benchmark.py
"""

from __future__ import annotations

import math
import platform
import re
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pypdf

from arabic_pdf_rag import ArabicRAGExtractor, normalize_arabic_text

_TOKEN_RE = re.compile(r"[\u0621-\u064A\uFE70-\uFEFF]+|[A-Za-z0-9][A-Za-z0-9\-]*")

# 10 realistic Arabic RAG queries mapped to their expected 1-indexed ground-truth page
EVAL_QUERIES: list[tuple[str, int]] = [
    ("تقييم كفاءة معالجة المستندات العربية في منصة GSD-AI", 1),
    ("معامل الدقة المستهدف في استرجاع الفقرات القانونية والمالية", 1),
    ("جدول تسعير مكونات البنية التحتية Valence RFQ", 2),
    ("تكلفة قاعدة المتجهات Qdrant وخادم المعالجة", 2),
    ("تشفير مستندات العملاء باستخدام معيار AES-256", 3),
    ("صلاحيات الوصول المبنية على الأدوار RBAC وحقن الأوامر", 3),
    ("سجل تدقيق غير قابل للتعديل لمدة ثلاث سنوات", 3),
    ("احترام علامات الترقيم العربية والفاصلة المنقوطة في التقطيع", 4),
    ("قياس نسبة الأحرف العربية لتحديد الصفحات التي تحتاج إلى OCR", 4),
    ("فهرسة 500 وثيقة مناقصات والموعد النهائي للتسليم في القاهرة", 5),
]

# 15 Arabic domain terms present in the 5-page ground-truth report
GROUND_TRUTH_TERMS: list[str] = [
    "تقرير",
    "الاسترجاع",
    "الاصطناعي",
    "المستندات",
    "تسعير",
    "المتجهات",
    "الصيانة",
    "تشفير",
    "تطبق",
    "صلاحيات",
    "العملاء",
    "التقطيع",
    "مناقصات",
    "الهجين",
    "القاهرة",
]


def _tokenize_raw(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


def _tokenize_normalized(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(normalize_arabic_text(text))]


def _bm25_top1_page(
    page_texts: list[tuple[int, str]],
    query: str,
    tokenizer: Callable[[str], list[str]],
) -> int:
    docs = [tokenizer(txt) for _, txt in page_texts]
    q_tokens = tokenizer(query)
    n_docs = len(docs)
    avg_dl = max(sum(len(d) for d in docs) / max(n_docs, 1), 1.0)

    df: Counter[str] = Counter()
    for d in docs:
        for tok in set(d):
            df[tok] += 1

    best_page = -1
    best_score = -1.0
    for (page_num, _), tokens in zip(page_texts, docs, strict=False):
        tf = Counter(tokens)
        dl = len(tokens)
        score = 0.0
        for q in q_tokens:
            if q not in tf:
                continue
            idf = math.log((n_docs - df[q] + 0.5) / (df[q] + 0.5) + 1.0)
            freq = tf[q]
            score += idf * (freq * 2.5) / (freq + 1.5 * (0.25 + 0.75 * dl / avg_dl))
        if score > best_score:
            best_score = score
            best_page = page_num

    return best_page if best_score > 0.0 else -1


def _presentation_forms_count(text: str) -> int:
    return sum(1 for ch in text if "\uFE70" <= ch <= "\uFEFF")


def evaluate_pipeline(
    name: str,
    pdf_path: Path,
    run_fn: Callable[[Path], list[tuple[int, str]]],
    tokenizer: Callable[[str], list[str]],
    iterations: int = 15,
) -> dict[str, object]:
    timings_ms: list[float] = []
    pages_out: list[tuple[int, str]] = []

    for _ in range(iterations):
        t0 = time.perf_counter()
        pages_out = run_fn(pdf_path)
        timings_ms.append((time.perf_counter() - t0) * 1000.0)

    full_text = "\n".join(txt for _, txt in pages_out)
    hits = sum(
        1 for q, expected_page in EVAL_QUERIES if _bm25_top1_page(pages_out, q, tokenizer) == expected_page
    )
    matched_terms = sum(1 for term in GROUND_TRUTH_TERMS if term in full_text)
    median_ms = statistics.median(timings_ms)
    n_pages = max(len(pages_out), 1)

    return {
        "pipeline": name,
        "pages": n_pages,
        "hit_at_1": f"{hits}/{len(EVAL_QUERIES)} ({hits / len(EVAL_QUERIES) * 100:.0f}%)",
        "term_recovery": f"{matched_terms}/{len(GROUND_TRUTH_TERMS)} ({matched_terms / len(GROUND_TRUTH_TERMS) * 100:.0f}%)",
        "presentation_forms": _presentation_forms_count(full_text),
        "median_ms": round(median_ms, 2),
        "pages_per_sec": round(n_pages / (median_ms / 1000.0), 1),
    }


def _run_raw_pypdf(pdf_path: Path) -> list[tuple[int, str]]:
    reader = pypdf.PdfReader(str(pdf_path))
    return [(idx, p.extract_text() or "") for idx, p in enumerate(reader.pages, start=1)]


def _run_arabic_rag(backend: str) -> Callable[[Path], list[tuple[int, str]]]:
    extractor = ArabicRAGExtractor(backend=backend, rtl_mode="auto")  # type: ignore[arg-type]

    def _runner(pdf_path: Path) -> list[tuple[int, str]]:
        pages = extractor.extract_pdf(pdf_path)
        # Include full chunking cost in the benchmark timing
        _ = extractor.chunk_document(pages, chunk_size=120, overlap=25)
        return [(p.page_number, p.clean_text) for p in pages]

    return _runner


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    root = Path(__file__).resolve().parent.parent
    harfbuzz_pdf = root / "benchmarks" / "sample_arabic_report.pdf"
    reportlab_pdf = root / "tests" / "fixtures" / "sample_arabic_reportlab.pdf"

    print(
        f"Environment: Python {platform.python_version()} | "
        f"OS: {platform.system()} {platform.release()} | "
        f"pypdf {pypdf.__version__}"
    )

    for label, pdf_path in [
        ("HarfBuzz Arabic PDF (5 pages, per-word reversed in pypdf)", harfbuzz_pdf),
        ("ReportLab Arabic PDF (5 pages, Presentation Forms-B)", reportlab_pdf),
    ]:
        if not pdf_path.is_file():
            continue

        print(f"\n### {label} (`{pdf_path.name}`, {pdf_path.stat().st_size:,} bytes)\n")
        rows = [
            evaluate_pipeline("Raw `pypdf` (baseline)", pdf_path, _run_raw_pypdf, _tokenize_raw),
            evaluate_pipeline(
                "`arabic-pdf-rag` (`pypdf`)", pdf_path, _run_arabic_rag("pypdf"), _tokenize_normalized
            ),
        ]
        try:
            import pymupdf  # noqa: F401

            rows.append(
                evaluate_pipeline(
                    "`arabic-pdf-rag` (`pymupdf`)",
                    pdf_path,
                    _run_arabic_rag("pymupdf"),
                    _tokenize_normalized,
                )
            )
        except ImportError:
            pass

        print(
            "| Pipeline | Retrieval Hit@1 | Arabic Term Recovery | Corrupted Glyphs (FE70-FEFF) | Median Time (ms) | Throughput (p/s) |"
        )
        print("|---|---:|---:|---:|---:|---:|")
        for r in rows:
            print(
                f"| {r['pipeline']} | {r['hit_at_1']} | {r['term_recovery']} | "
                f"{r['presentation_forms']} | {r['median_ms']} ms | {r['pages_per_sec']} |"
            )


if __name__ == "__main__":
    main()
