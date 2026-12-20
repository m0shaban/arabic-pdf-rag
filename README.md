# `arabic-pdf-rag`

<div align="center">

[![CI](https://github.com/m0shaban/arabic-pdf-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/m0shaban/arabic-pdf-rag/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/arabic-pdf-rag.svg?style=flat-square&color=blue)](https://pypi.org/project/arabic-pdf-rag/)
[![Python Versions](https://img.shields.io/pypi/pyversions/arabic-pdf-rag.svg?style=flat-square)](https://pypi.org/project/arabic-pdf-rag/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](https://opensource.org/licenses/MIT)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json&style=flat-square)](https://github.com/astral-sh/ruff)
[![Typed](https://img.shields.io/badge/typing-mypy%20strict-blue.svg?style=flat-square)](https://mypy-lang.org/)

**Arabic-First PDF Extraction, Logical RTL Restoration & Structural Chunking for RAG Pipelines.**

Runs 100% locally and offline — built for air-gapped document intelligence (`GSD-AI`) and Arabic RFQ / contract workflows (`Valence`).

</div>

---

## Why This Library Exists

Standard PDF extractors (`pypdf`, etc.) break Arabic RAG pipelines in three recurring ways:

1. **Reversed Arabic character streams:** Depending on the PDF generator (HarfBuzz, Word, ReportLab, ERP exporters), extracted Arabic arrives either **per-word reversed** (`ﺮﻳﺮﻘﺗ ﻢﻴﻴﻘﺗ`) or **full-line visually reversed**.
2. **Presentation Forms-B (`U+FE70–U+FEFF`):** Extracted glyphs remain in visual presentation forms instead of canonical Arabic Unicode (`U+0621–U+064A`), causing **0% exact keyword match** in BM25 and degraded multilingual embeddings.
3. **The hidden `NFKC` Shadda bug:** Calling `unicodedata.normalize("NFKC", text)` naively turns Presentation Forms-A diacritic ligatures like `U+FC60` (`ARABIC LIGATURE SHADDA WITH FATHA ISOLATED FORM`) into a **leading space + combining marks**, splitting words like `"تُطبَّق"` into `"تطب ق"`.

**Before (`pypdf` raw output on `benchmarks/sample_arabic_report.pdf`):**
```text
ﺮﻳﺮﻘﺗ ﻢﻴﻴﻘﺗ ﺔﻤﻈﻧﺃ ﻉﺎﺟﺮﺘﺳﻻﺍ ﺯﺰﻌﻤﻟﺍ ءﺎﻛﺬﻟﺎﺑ ﻲﻋﺎﻨﻄﺻﻻﺍ )RAG) - 2026
```

**After (`arabic-pdf-rag` with `rtl_mode="auto"`):**
```text
تقرير تقييم انظمة الاسترجاع المعزز بالذكاء الاصطناعي (RAG) - 2026
```

---

## Key Capabilities

- **Automatic 3-Mode RTL Detection (`detect_rtl_orientation`):** Distinguishes `logical`, `visual_words` (per-word reversed), and `visual_line` (full-line visual) streams using contextual Presentation Forms-B analysis + Arabic syntactic cues — without ever corrupting already-logical text.
- **Safe Arabic Normalization (`normalize_arabic_text`):** Maps Presentation Forms-A/B diacritics and Lam-Alef ligatures (`ﻻ/ﻷ/ﻹ/ﻵ`) before `NFKC` (preventing mid-word splits), strips Harakat/Tatweel/BiDi control chars, fixes soft hyphens (`Air\xadGapped` -> `Air-Gapped`), and provides opt-in flags for `ة -> ه`, `ى -> ي`, and `٠-٩ -> 0-9`.
- **Arabic-Aware Structural Chunking (`chunk_document`):** Splits along Arabic/Latin sentence boundaries (`؟`, `؛`, `.`, `!`) with configurable overlap, keeps pipe/tab tables intact, and repeats table headers when large tables split across chunks.
- **Dual Extraction Backends:** Lightweight default `pypdf` backend + optional high-speed `pymupdf` backend (`pip install "arabic-pdf-rag[pymupdf]"`).
- **Rich RAG Metadata:** Emits `doc_id`, `source_page`, `chunk_type` (`text` | `table`), `word_count`, `char_count`, and `arabic_ratio` (useful for triggering OCR fallback on scanned pages).

---

## Installation

```bash
pip install arabic-pdf-rag

# Optional high-speed PyMuPDF backend
pip install "arabic-pdf-rag[pymupdf]"

# Or with uv
uv add arabic-pdf-rag
```

---

## Quickstart

### 1. One-Step Extract & Chunk for Vector Stores

```python
from arabic_pdf_rag import ArabicRAGExtractor

extractor = ArabicRAGExtractor(backend="pypdf", rtl_mode="auto")
chunks = extractor.extract_and_chunk(
    "benchmarks/sample_arabic_report.pdf",
    chunk_size=120,
    overlap=25,
)

for chunk in chunks[:2]:
    print(chunk.chunk_id, chunk.metadata["chunk_type"], chunk.metadata["arabic_ratio"])
    print(chunk.text[:160])
```

### 2. Inspect Pages & Normalize Custom Queries

```python
from arabic_pdf_rag import ArabicRAGExtractor, NormalizationConfig, normalize_arabic_text

config = NormalizationConfig(
    remove_diacritics=True,
    normalize_alef=True,
    normalize_arabic_digits=True,  # ٠-٩ -> 0-9
)
extractor = ArabicRAGExtractor(normalizer_config=config)
pages = extractor.extract_pdf("benchmarks/sample_arabic_report.pdf")

print(pages[0].detected_orientation, pages[0].was_reversed)
print(normalize_arabic_text("تُطبَّق الصلاحيات في ٢٠٢٦", config=config))
# -> "تطبق الصلاحيات في 2026"
```

### 3. Run the End-to-End Arabic BM25 Retrieval Demo

```bash
python examples/quickstart_rag.py
```

---

## Reproducible Arabic Benchmark

Measured directly on the committed 5-page Arabic PDFs (`benchmarks/sample_arabic_report.pdf` and `tests/fixtures/sample_arabic_reportlab.pdf`) across **10 Arabic domain queries** and **15 ground-truth Arabic terms** (median of 15 runs; Python 3.12.10, Windows 11, `pypdf 7.4.1`).

Reproduce locally:

```bash
python benchmarks/run_benchmark.py
```

### HarfBuzz Arabic PDF (5 pages, per-word reversed in `pypdf`)

| Pipeline | Retrieval Hit@1 | Arabic Term Recovery | Corrupted Glyphs (`FE70–FEFF`) | Median Time | Throughput |
|---|---:|---:|---:|---:|---:|
| Raw `pypdf` (baseline) | 5/10 (50%)* | 0/15 (0%) | 1,730 | 179.10 ms | 27.9 p/s |
| `arabic-pdf-rag` (`pypdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | 191.02 ms | 26.2 p/s |
| `arabic-pdf-rag` (`pymupdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | **14.02 ms** | **356.6 p/s** |

### ReportLab Arabic PDF (5 pages, Presentation Forms-B)

| Pipeline | Retrieval Hit@1 | Arabic Term Recovery | Corrupted Glyphs (`FE70–FEFF`) | Median Time | Throughput |
|---|---:|---:|---:|---:|---:|
| Raw `pypdf` (baseline) | 7/10 (70%)* | 0/15 (0%) | 1,735 | 26.00 ms | 192.3 p/s |
| `arabic-pdf-rag` (`pypdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | 32.70 ms | 152.9 p/s |
| `arabic-pdf-rag` (`pymupdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | **12.15 ms** | **411.6 p/s** |

*\*Baseline `pypdf` only matched queries containing ASCII tokens (`GSD-AI`, `Qdrant`, `AES-256`); Arabic term matching was 0/15.*

---

## Scope & Limitations

- **Text-layer PDFs only:** This package extracts and repairs embedded PDF text streams. For scanned image-only PDFs (where `page.clean_text == ""` or `page.arabic_ratio == 0.0`), route those pages to an OCR engine before chunking.
- **Visual display helper:** `fix_bidi_text()` is retained only for visual-only renderers (ReportLab/Pillow/terminals). Do **not** enable `reshape_bidi=True` when feeding text into embeddings or search indexes.

---

## MCP Server (Claude Desktop / Cursor / Antigravity)

`arabic-pdf-rag` ships a zero-dependency **Model Context Protocol (MCP)** stdio server exposing `extract_arabic_pdf`, `normalize_arabic_text`, `detect_rtl_orientation`, and `chunk_arabic_text`:

```json
{
  "mcpServers": {
    "arabic-pdf-rag": {
      "command": "arabic-pdf-rag-mcp"
    }
  }
}
```

Or invoke directly without scripts on `PATH`: `python -m arabic_pdf_rag.mcp_server`.

---

## Development & Verification

```bash
git clone https://github.com/m0shaban/arabic-pdf-rag.git
cd arabic-pdf-rag
pip install -e ".[dev]"

pytest -v
ruff check src tests examples benchmarks
mypy src
```

---

## License & Author

Distributed under the **MIT License**. See [LICENSE](LICENSE).

- **Author:** [Mohamed Shaban](https://github.com/m0shaban) — Forward Deployed Engineer (FDE) / AI Solutions Engineer · [Nisronix](https://nisronix.com) (`m.shaban@nisronix.com` · `info@nisronix.com`)
