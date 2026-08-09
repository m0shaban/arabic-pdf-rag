# Arabic PDF RAG (`arabic-pdf-rag`)

<div align="center">

[![PyPI version](https://img.shields.io/pypi/v/arabic-pdf-rag.svg?style=flat-square&color=blue)](https://pypi.org/project/arabic-pdf-rag/)
[![Python Versions](https://img.shields.io/pypi/pyversions/arabic-pdf-rag.svg?style=flat-square)](https://pypi.org/project/arabic-pdf-rag/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg?style=flat-square)](https://github.com/astral-sh/ruff)
[![Type Checked: mypy](https://img.shields.io/badge/type%20checked-mypy-blue.svg?style=flat-square)](https://mypy-lang.org/)
[![Nesronix Ecosystem](https://img.shields.io/badge/Nesronix-Ecosystem-blueviolet.svg?style=flat-square)](https://nesronix.org)

**Arabic-First PDF Extraction, RTL Normalization & Table Chunking Engine for RAG Systems**

[Nesronix Community](https://nesronix.org) • [PyPI Package](https://pypi.org/project/arabic-pdf-rag/) • [Author Portfolio](https://msalatmani.org)

</div>

---

## ⚡ Overview & Value Proposition

`arabic-pdf-rag` is a production-ready, enterprise-grade Python library developed as part of the **Nesronix & RoboVAI** open-source AI infrastructure ecosystem.

Built with strict performance benchmarks, comprehensive type safety (`py.typed`), and zero unnecessary runtime dependencies, `arabic-pdf-rag` enables developers to build scalable, resilient AI and backend applications with minimal boilerplate.

```
┌────────────────────────────────────────────────────────┐
│               Application Layer (FastAPI / Streamlit / CLI) │
└───────────────────────────┬────────────────────────────┘
                            │
              ▼───────────────────────────▼
              │      Arabic PDF RAG      │
              │  (Async-Ready • Type-Safe • Modular Core)│
              ▲───────────────────────────▲
                            │
┌───────────────────────────┴────────────────────────────┐
│      Production Infrastructure (Cloud / Docker / Edge)  │
└────────────────────────────────────────────────────────┘
```

---

## 🚀 Key Features

- **Arabic RTL & BiDi Reshaping**: Automatically fixes inverted or reversed Arabic letters extracted from PDFs.
- **Orthographic Normalization**: Unifies Alef forms (أ/إ/آ -> ا), removes Tatweel (ـ), and strips Harakat.
- **RAG-Optimized Semantic Chunking**: Respects Arabic sentence boundaries and paragraph structures.
- **Zero API Dependencies**: Runs completely locally and offline for air-gapped security.
- **Production Grade**: Type annotated (`py.typed`), battle-tested on enterprise documents.

---

## 📦 Installation

Install the package directly from **PyPI**:

```bash
# Using pip
pip install arabic-pdf-rag

# Using uv (High speed package manager)
uv add arabic-pdf-rag

# Using poetry
poetry add arabic-pdf-rag
```

---

## 💡 Quickstart

```python
from arabic_pdf_rag import ArabicRAGExtractor, normalize_arabic_text

# 1. Normalize raw Arabic text (removes tatweel, cleans diacritics, normalizes Alef)
clean_text = normalize_arabic_text("مَرْحَبًا بِكُمْ فِي مَشْرُوعِ الذَّكَاءِ الاصْطِنَاعِيِّ")
print(clean_text)

# 2. Extract and chunk PDF for RAG vector stores
extractor = ArabicRAGExtractor(reshape_bidi=True)
# pages = extractor.extract_pages("sample_arabic_doc.pdf")
```

---

## 🛠️ Enterprise Architecture & Verification

All packages in the Nesronix ecosystem adhere to strict software quality assurance guidelines:

- **100% Type-Checked:** Complete PEP 561 compliance with `py.typed` embedded.
- **Automated CI/CD:** Cross-platform multi-Python matrix testing (Python 3.8 through 3.13) via GitHub Actions.
- **Modern Packaging:** Full PEP 517 / PEP 621 compliance (`pyproject.toml`).

---

## 🤝 Contributing

Contributions are welcome! Please read our [CONTRIBUTING.md](CONTRIBUTING.md) guide and submit pull requests to the main repository.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Run the Test Suite (`pytest`)
4. Commit your Changes (`git commit -m 'feat: Add some AmazingFeature'`)
5. Push to the Branch (`git push origin feature/AmazingFeature`)
6. Open a Pull Request

---

## 📄 License & Authors

Distributed under the **MIT License**. See [LICENSE](LICENSE) for more information.

- **Author & Architect:** [Mohamed Shaban (محمد شعبان العتماني)](https://github.com/m0shaban) — *Applied AI Engineer* ([msalatmani.org](https://msalatmani.org))
- **Community:** [Nesronix Community](https://nesronix.org) • [GitHub @Nesronix](https://github.com/Nesronix)
