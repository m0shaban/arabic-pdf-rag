# Changelog

All notable changes to `arabic-pdf-rag` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-20

### Added
- Zero-dependency MCP (`stdio` JSON-RPC 2.0) server (`arabic_pdf_rag.mcp_server`) and `arabic-pdf-rag-mcp` CLI entry point exposing `extract_arabic_pdf`, `normalize_arabic_text`, `detect_rtl_orientation`, and `chunk_arabic_text`.
- End-to-end subprocess stdio MCP server test suite (`tests/test_mcp_server.py`).

## [0.2.0] - 2026-12-18

### Fixed
- **Critical RAG corruption bug:** Disabled visual `fix_bidi_text()` reshaping by default (`reshape_bidi=False`) so extracted text remains in canonical logical Arabic Unicode instead of reversed Presentation Forms-B.
- **Unicode NFKC Shadda splitting bug:** Mapped Presentation Forms-A/B diacritic ligatures (`U+FC5E–U+FC63`, `U+FE70–U+FE7F`) to pure combining diacritics prior to `NFKC` so words like `تُطبَّق` never split into `تطب ق`.
- Soft hyphen (`U+00AD`) and non-breaking space (`U+00A0`) normalization for bilingual terms (`Air-Gapped`, `GSD-AI`).
- Fixed missing `extract_pages()` alias referenced in README and added strict `ChunkingConfig` input validation.

### Added
- Automatic 3-mode RTL orientation detection (`detect_rtl_orientation`: `logical`, `visual_words`, `visual_line`) and logical restoration (`restore_logical_arabic`).
- Configurable `NormalizationConfig` (optional Teh Marbuta, Alef Maksura, Arabic-Indic digits, newline preservation) and `arabic_ratio()` page metric.
- Arabic-aware structural chunker (`chunker.py`) respecting Arabic sentence boundaries (`؟`, `؛`, `.`, `!`) and preserving/repeating headers for split tables.
- Optional `pymupdf` backend (`pip install "arabic-pdf-rag[pymupdf]"`) and `extract_and_chunk()` one-step helper, accepting `Path`, `str`, `bytes`, and `BinaryIO`.
- Real multi-page Arabic PDF fixtures (`tests/fixtures/`), 20 unit & integration tests, runnable BM25 quickstart (`examples/quickstart_rag.py`), and reproducible Arabic benchmark (`benchmarks/run_benchmark.py`).
- GitHub Actions CI running `ruff`, `mypy`, `pytest` matrix, example/benchmark smoke checks, and `python -m build`.

### Removed
- Redundant `setup.py` in favor of PEP 621 `pyproject.toml`.

## [0.1.0] - 2026-08-10

### Added
- Initial package scaffold with basic `normalize_arabic_text`, `fix_bidi_text`, and `ArabicRAGExtractor`.
