# Contributing to `arabic-pdf-rag`

Contributions, bug reports, and real-world Arabic PDF edge cases are welcome!

## Development Setup

```bash
git clone https://github.com/m0shaban/arabic-pdf-rag.git
cd arabic-pdf-rag
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Verification Before Opening a PR

All checks below run automatically in GitHub Actions CI:

```bash
pytest -v
ruff check src tests examples benchmarks
mypy src
python examples/quickstart_rag.py
python benchmarks/run_benchmark.py
```

## Reporting Arabic Extraction Bugs

If a specific Arabic PDF extracts incorrectly, please share:
1. A minimal redacted sample PDF (or the raw `page.raw_text` snippet),
2. The `backend` (`pypdf` or `pymupdf`) and `page.detected_orientation`, and
3. The expected logical Arabic output.
