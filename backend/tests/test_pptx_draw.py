"""The preview/PDF of a presentation shows the real deck, in every template.

Run: python tests/test_pptx_draw.py   (from backend/, no AI, no database)
"""
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pypdfium2 as pdfium

from app import pptx_draw, subject_templates
from app.export_builder import _DECK_THEMES, build_presentation_pptx


def slide(title, kind="explanation", bullets=(), visual=None):
    return {"title": title, "kind": kind, "bullet_points": list(bullets), "visual": visual}


def chart(kind, *series):
    return {"type": "chart", "data": {"chart_type": kind, "categories": ["Як", "Ду"], "series": [
        {"name": f"Қатор {i}", "values": list(v)} for i, v in enumerate(series)]}}


DECK = {
    "title": "Муодилаи квадратӣ", "description": "Дарс бо $x^2$", "subject": "Алгебра",
    "grade": "8 класс", "language": "Тоҷикӣ",
    "slides": [
        slide("Формулаҳо", bullets=["Реша $x=\\frac{-b\\pm\\sqrt{b^2-4ac}}{2a}$", "$H_2O$", "$\\frac{1}{2}$"]),
        slide("Доира", visual=chart("pie", (60, 40))),
        slide("Хат", visual=chart("line", (1.5, 2), (3, 1))),
        slide("Сутун", visual=chart("bar", (5, -2), (0, 0))),
        slide("Ҷадвал", visual={"type": "table", "data": {"headers": ["А", "Б"], "rows": [["1", "2"]]}}),
        slide("Ғояҳо", "example", ["Ғояи нав", "Чаро савол?", "Бозӣ", "Шабака", "Энергия"]),
        slide("Холӣ"),
    ],
}


def main():
    for template in [*subject_templates.TEMPLATES, *_DECK_THEMES]:
        pdf = pptx_draw.to_pdf(build_presentation_pptx(dict(DECK, template=template)).getvalue())
        document = pdfium.PdfDocument(pdf.getvalue())
        assert len(document) == len(DECK["slides"]) + 1, template
        width, height = document[0].get_size()
        assert width > height, f"{template}: the page is a slide, not A4"
        text = document[0].get_textpage().get_text_range()
        assert "квадрат" in text.lower(), f"{template}: no title on the cover"
        print("PASS", template)

    from app.routers.materials import _presentation_pdf_detailed
    pdf, accurate = _presentation_pdf_detailed(DECK)
    page = pdfium.PdfDocument(pdf.getvalue())[0]
    assert accurate and page.get_width() > page.get_height()
    print("PASS the site uses the drawn deck")


if __name__ == "__main__":
    main()
