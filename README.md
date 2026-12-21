# arabic-pdf-rag

[![CI](https://github.com/m0shaban/arabic-pdf-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/m0shaban/arabic-pdf-rag/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/arabic-pdf-rag.svg?style=flat-square&color=blue)](https://pypi.org/project/arabic-pdf-rag/)
[![Python Versions](https://img.shields.io/pypi/pyversions/arabic-pdf-rag.svg?style=flat-square)](https://pypi.org/project/arabic-pdf-rag/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](https://opensource.org/licenses/MIT)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json&style=flat-square)](https://github.com/astral-sh/ruff)
[![Typed](https://img.shields.io/badge/typing-mypy%20strict-blue.svg?style=flat-square)](https://mypy-lang.org/)
[![m0shaban/arabic-pdf-rag MCP server](https://glama.ai/mcp/servers/m0shaban/arabic-pdf-rag/badges/score.svg)](https://glama.ai/mcp/servers/m0shaban/arabic-pdf-rag)

Arabic-first PDF extraction, logical RTL restoration, scanned OCR cleaning, and structural chunking for local RAG pipelines. Runs offline with zero cloud calls.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/arabic-rag-pipeline-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/arabic-rag-pipeline-light.svg">
  <img alt="arabic-pdf-rag 4-stage pipeline and measured HarfBuzz benchmark" src="./assets/arabic-rag-pipeline-light.svg" width="100%">
</picture>

## What breaks in standard PDF extraction

When you run `pypdf` directly on Arabic PDFs, three bugs ruin search and embeddings:

1. **Reversed Arabic character streams:** depending on the producer (HarfBuzz, Word, ReportLab, ERP exporters), Arabic text comes out either per-word reversed (`ﺮﻳﺮﻘﺗ ﻢﻴﻴﻘﺗ`) or full-line visually reversed.
2. **Presentation Forms-B (`U+FE70-U+FEFF`):** glyphs stay in visual presentation forms instead of canonical Arabic Unicode (`U+0621-U+064A`), giving 0% exact keyword match in BM25.
3. **The `NFKC` Shadda bug:** calling `unicodedata.normalize("NFKC", text)` blindly turns Presentation Forms-A diacritic ligatures like `U+FC60` into a leading space plus combining mark, splitting words like `"تُطبَّق"` into `"تطب ق"`.

Before (raw `pypdf` on `benchmarks/sample_arabic_report.pdf`):

```text
ﺮﻳﺮﻘﺗ ﻢﻴﻴﻘﺗ ﺔﻤﻈﻧﺃ ﻉﺎﺟﺮﺘﺳﻻﺍ ﺯﺰﻌﻤﻟﺍ ءﺎﻛﺬﻟﺎﺑ ﻲﻋﺎﻨﻄﺻﻻﺍ )RAG) - 2026
```

After (`arabic-pdf-rag` with `rtl_mode="auto"`):

```text
تقرير تقييم انظمة الاسترجاع المعزز بالذكاء الاصطناعي (RAG) - 2026
```

## Capabilities

- **3-mode RTL detection (`detect_rtl_orientation`):** distinguishes `logical`, `visual_words`, and `visual_line` using Presentation Forms-B context and Arabic cues without reversing already-logical text.
- **Safe normalization (`normalize_arabic_text`):** maps Presentation Forms-A/B diacritics and Lam-Alef ligatures before `NFKC`, strips Harakat/Tatweel/BiDi controls, fixes soft hyphens, and offers opt-in flags for `ة -> ه`, `ى -> ي`, and `٠-٩ -> 0-9`.
- **Acronym-safe OCR cleaning (`clean_arabic_ocr_text`):** joins broken `ال` and preposition splits (`ب ال نظام` -> `بالنظام`), strips corrupt OCR glyphs before RTL scoring, preserves uppercase 2-letter acronyms (`AI`, `IT`, `HR`, `QA`, `SA`, `AE`, `EG`), and handles trailing punctuation.
- **Structural RAG chunking (`chunk_document`):** splits on Arabic and Latin sentence boundaries (`؟`, `؛`, `.`, `!`) with overlap, keeps pipe/tab tables intact, and repeats table headers on splits.
- **Two backends:** lightweight `pypdf` by default, optional fast `pymupdf` (`pip install "arabic-pdf-rag[pymupdf]"`).
- **Metadata:** emits `doc_id`, `source_page`, `chunk_type` (`text` or `table`), `word_count`, `char_count`, and `arabic_ratio` for routing scanned pages to OCR.

## Installation

```bash
pip install arabic-pdf-rag

# Optional PyMuPDF backend
pip install "arabic-pdf-rag[pymupdf]"

# Or with uv
uv add arabic-pdf-rag
```

## Quickstart

### 1. Extract and chunk for vector stores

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

### 2. Inspect pages and normalize queries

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

### 3. Run the BM25 retrieval demo

```bash
python examples/quickstart_rag.py
```

## Reproducible Arabic benchmark

Measured on the committed 5-page Arabic PDFs (`benchmarks/sample_arabic_report.pdf` and `tests/fixtures/sample_arabic_reportlab.pdf`) across 10 Arabic queries and 15 ground-truth Arabic terms (median of 15 runs; Python 3.12.10, Windows 11, `pypdf 7.4.1`).

```bash
python benchmarks/run_benchmark.py
```

### HarfBuzz Arabic PDF (5 pages, per-word reversed in `pypdf`)

| Pipeline | Retrieval Hit@1 | Arabic Term Recovery | Corrupt Glyphs (`FE70-FEFF`) | Median Time | Throughput |
|---|---:|---:|---:|---:|---:|
| Raw `pypdf` (baseline) | 5/10 (50%)* | 0/15 (0%) | 1,730 | 179.10 ms | 27.9 p/s |
| `arabic-pdf-rag` (`pypdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | 191.02 ms | 26.2 p/s |
| `arabic-pdf-rag` (`pymupdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | **14.02 ms** | **356.6 p/s** |

### ReportLab Arabic PDF (5 pages, Presentation Forms-B)

| Pipeline | Retrieval Hit@1 | Arabic Term Recovery | Corrupt Glyphs (`FE70-FEFF`) | Median Time | Throughput |
|---|---:|---:|---:|---:|---:|
| Raw `pypdf` (baseline) | 7/10 (70%)* | 0/15 (0%) | 1,735 | 26.00 ms | 192.3 p/s |
| `arabic-pdf-rag` (`pypdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | 32.70 ms | 152.9 p/s |
| `arabic-pdf-rag` (`pymupdf`) | **10/10 (100%)** | **15/15 (100%)** | **0** | **12.15 ms** | **411.6 p/s** |

*\*Baseline `pypdf` only matched queries containing ASCII tokens (`GSD-AI`, `Qdrant`, `AES-256`). Arabic term matching was 0/15.*

## Scope and limitations

- **Text-layer PDFs only:** for scanned image-only PDFs (where `page.clean_text == ""` or `page.arabic_ratio == 0.0`), run OCR first, then pass the output to `clean_arabic_ocr_text`.
- **Visual display helper:** `fix_bidi_text()` is for visual-only renderers (ReportLab, Pillow, terminals). Leave `reshape_bidi=False` when feeding embeddings or search indexes.

## MCP server

Exposes 5 tools over zero-dependency JSON-RPC 2.0 `stdio`: `extract_arabic_pdf`, `normalize_arabic_text`, `detect_rtl_orientation`, `chunk_arabic_text`, and `clean_arabic_ocr_text`.

```json
{
  "mcpServers": {
    "arabic-pdf-rag": {
      "command": "uvx",
      "args": ["--from", "arabic-pdf-rag", "arabic-pdf-rag-mcp"]
    }
  }
}
```

Or run directly: `python -m arabic_pdf_rag.mcp_server`.

## Development

```bash
git clone https://github.com/m0shaban/arabic-pdf-rag.git
cd arabic-pdf-rag
pip install -e ".[dev]"

pytest -v
ruff check src tests examples benchmarks
mypy src
```

## License and author

MIT License. See [LICENSE](LICENSE).

- **Author:** [Mohamed Shaban](https://github.com/m0shaban), Forward Deployed Engineer / AI Solutions Engineer at [Nisronix](https://nisronix.com) (`m.shaban@nisronix.com` · `info@nisronix.com`).
