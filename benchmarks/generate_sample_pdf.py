"""Generate realistic multi-page Arabic PDF fixtures for tests and benchmarks.

This script creates real Arabic PDFs using embedded TrueType fonts (subsetted)
to reproduce the two real-world Arabic PDF encodings found in enterprise docs:
1. Visual-order / Presentation Forms-B PDF (typical of ERP reports, ReportLab,
   legacy PDF exporters).
2. Logical-order Unicode PDF (typical of modern browser / HarfBuzz exports).

Run this script once on a machine with Arabic TTF fonts to regenerate the
committed sample PDFs.
"""

from __future__ import annotations

import sys
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ARABIC_REPORT_PAGES: list[tuple[str, list[str]]] = [
    (
        "تقرير تقييم أنظمة الاسترجاع المعزز بالذكاء الاصطناعي (RAG) - 2026",
        [
            "ملخص تنفيذي: يهدف هذا التقرير الفني إلى تقييم كفاءة معالجة المستندات العربية",
            "بصيغة PDF داخل البيئات المحلية المعزولة (Air-Gapped) مثل منصة GSD-AI.",
            "تواجه معظم أنظمة البحث التقليدية مشاكل حادة في انعكاس الحروف العربية ودمج اللام ألف.",
            "الحل المقترح يعتمد على استعادة الترتيب المنطقي للنص وتطبيع الهمزات وإزالة التشكيل.",
            "معامل الدقة المستهدف في استرجاع الفقرات القانونية والمالية هو 95% على الأقل.",
        ],
    ),
    (
        "جدول تسعير مكونات البنية التحتية السحابية والمحلية (Valence RFQ)",
        [
            "البند | المواصفة الفنية | التكلفة السنوية | الحالة",
            "خادم المعالجة | GPU محلي لتشغيل النماذج اللغوية | 12000 USD | معتمد",
            "قاعدة المتجهات | Qdrant مخزن محلي مع نسخ احتياطي | 1800 USD | معتمد",
            "محرك استخراج PDF | حزمة arabic-pdf-rag مفتوحة المصدر | 0 USD | جاهز",
            "بوابة التوجيه | llm-failover-router مع تبديل تلقائي | 600 USD | قيد الاختبار",
            "ملاحظة مالية: الأسعار المذكورة تشمل الصيانة الدورية والدعم الفني على مدار العام.",
        ],
    ),
    (
        "ضوابط الأمن السيبراني وحوكمة البيانات المؤسسية",
        [
            "يجب تشفير جميع مستندات العملاء أثناء التخزين والنقل باستخدام معيار AES-256.",
            "تُطبَّق صلاحيات الوصول المبنية على الأدوار (RBAC) لمنع الوصول غير المصرح به إلى العقود.",
            "يُحظر إرسال النصوص السرية إلى أي واجهة برمجية خارجية بدون موافقة فريق أمن المعلومات.",
            "يجب فحص كل مدخلات المستخدم ضد هجمات حقن الأوامر (Prompt Injection) قبل التمرير للنموذج.",
            "تُسجَّل جميع عمليات الاستعلام في سجل تدقيق غير قابل للتعديل لمدة ثلاث سنوات.",
        ],
    ),
    (
        "معايير تقسيم النصوص العربية (Semantic & Structural Chunking)",
        [
            "التقطيع العشوائي بعدد ثابت من الكلمات يقطع الجمل العربية في منتصف المعنى؟ نعم بالتأكيد!",
            "لذلك يعتمد النظام الجديد على احترام علامات الترقيم العربية مثل الفاصلة المنقوطة وعلامة الاستفهام.",
            "عند وجود جداول تسعير أو مواصفات فنية، يتم الحفاظ على رأس الجدول مع كل شريحة لتفادي فقدان السياق.",
            "التداخل الذكي بين الشرائح (Overlap) يحافظ على ترابط الأفكار دون تضخيم حجم الفهرس.",
            "تدعم الحزمة أيضاً قياس نسبة الأحرف العربية في كل صفحة لتحديد الصفحات التي تحتاج إلى OCR.",
        ],
    ),
    (
        "خطة التشغيل الميداني والاعتماد النهائي للمشروع",
        [
            "المرحلة الأولى: فهرسة 500 وثيقة مناقصات ومواصفات هندسية باللغتين العربية والإنجليزية.",
            "المرحلة الثانية: اختبار دقة الاسترجاع عبر 50 استعلاماً حقيقياً من مهندسي المشتريات والمبيعات.",
            "المرحلة الثالثة: ربط مخرجات التقطيع مع محرك البحث الهجين (BM25 + Dense Embeddings).",
            "الموعد النهائي لتسليم النسخة الإنتاجية الأولى هو الربع الأول من عام 2026.",
            "للاستفسارات الفنية يرجى التواصل مع فريق هندسة الذكاء الاصطناعي التطبيقي في القاهرة.",
        ],
    ),
]


def _find_arabic_font() -> Path:
    candidates = [
        Path(r"C:\Windows\Fonts\tahoma.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\trado.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("No Arabic-capable TrueType font found on this system.")


def _shape_visual(text: str) -> str:
    return str(get_display(arabic_reshaper.reshape(text)))


def build_visual_arabic_pdf(output_path: Path) -> Path:
    """Create a real multi-page Arabic PDF using visual-order Presentation Forms."""
    font_path = _find_arabic_font()
    pdfmetrics.registerFont(TTFont("ArabicArial", str(font_path)))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4

    for page_idx, (title, lines) in enumerate(ARABIC_REPORT_PAGES, start=1):
        y = height - 70
        c.setFont("ArabicArial", 14)
        c.drawRightString(width - 50, y, _shape_visual(title))
        y -= 35

        c.setFont("ArabicArial", 11)
        for line in lines:
            c.drawRightString(width - 50, y, _shape_visual(line))
            y -= 24

        c.setFont("ArabicArial", 9)
        footer = f"صفحة {page_idx} من {len(ARABIC_REPORT_PAGES)}"
        c.drawCentredString(width / 2, 40, _shape_visual(footer))
        c.showPage()

    c.save()
    return output_path


def build_harfbuzz_arabic_pdf(output_path: Path, pages_count: int = 5) -> Path:
    """Create a modern Arabic PDF via PyMuPDF HarfBuzz + embedded Arial TTF.

    When parsed by `pypdf`, this real-world PDF type produces per-word reversed
    Arabic Presentation Forms-B + non-breaking spaces + soft hyphens.
    """
    import pymupdf

    font_path = _find_arabic_font()
    archive = pymupdf.Archive(str(font_path.parent))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for page_idx, (title, lines) in enumerate(ARABIC_REPORT_PAGES[:pages_count], start=1):
        page = doc.new_page(width=595, height=842)
        paragraphs_html = "".join(f"<p>{line}</p>" for line in lines)
        html = f"""
        <style>
        @font-face {{ font-family: EmbeddedArabic; src: url("{font_path.name}"); }}
        body {{
            font-family: EmbeddedArabic;
            direction: rtl;
            font-size: 11.5pt;
            line-height: 1.65;
            text-align: right;
        }}
        h2 {{ font-size: 14pt; margin-bottom: 12pt; }}
        p {{ margin: 6pt 0; }}
        .footer {{ margin-top: 24pt; font-size: 9pt; text-align: center; color: #555; }}
        </style>
        <body>
            <h2>{title}</h2>
            {paragraphs_html}
            <p class="footer">صفحة {page_idx} من {pages_count}</p>
        </body>
        """
        rect = pymupdf.Rect(45, 45, 550, 795)
        page.insert_htmlbox(rect, html, archive=archive)

    doc.subset_fonts()
    doc.save(str(output_path), garbage=4, deflate=True)
    doc.close()
    return output_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    bench_pdf = build_harfbuzz_arabic_pdf(root / "benchmarks" / "sample_arabic_report.pdf", pages_count=5)
    test_reportlab_pdf = build_visual_arabic_pdf(root / "tests" / "fixtures" / "sample_arabic_reportlab.pdf")
    test_harfbuzz_pdf = build_harfbuzz_arabic_pdf(
        root / "tests" / "fixtures" / "sample_arabic_harfbuzz.pdf", pages_count=2
    )
    print(f"Generated: {bench_pdf} ({bench_pdf.stat().st_size} bytes)")
    print(f"Generated: {test_reportlab_pdf} ({test_reportlab_pdf.stat().st_size} bytes)")
    print(f"Generated: {test_harfbuzz_pdf} ({test_harfbuzz_pdf.stat().st_size} bytes)")
    sys.exit(0)
