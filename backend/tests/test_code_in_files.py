"""Program code keeps its lines and indentation in Word and PDF.
python -m tests.test_code_in_files"""
import io

import docx
import pypdfium2 as pdfium

from app.docx_builder import build_konspekt_docx, build_test_docx
from app.export_builder import build_test_pdf
from app.konspekt_builder import build_konspekt_pdf

CODE = 'x = 5\nif x < 7:\n    print("A&B")\nelse:\n    print("no")'
LESSON = {
    "title": "Python", "subject": "Информатика", "grade": "8", "language": "Таджикский",
    "objectives": ["a"], "main_content": "matn",
    "code_blocks": [{"language": "python", "code": CODE.replace("x", "a1"), "explanation": "e"}],
    "worked_examples": [{"problem": "Барномаро хонед", "code": CODE.replace("x", "b2"), "solution": "A&B"}],
    "practice_problems": [{"problem": "Чӣ чоп мешавад?", "code": CODE.replace("x", "c3"), "answer": "A"}],
}
TEST = {"title": "T", "subject": "Информатика", "grade": "8", "language": "Таджикский", "questions": [
    {"type": "single", "question": "Чӣ чоп мешавад?\n" + CODE.replace("x", "d4"), "options": ["a", "b"], "correct_index": 0},
    {"type": "open_ended", "question": "Нависед", "model_answer": CODE.replace("x", "e5")}]}


def pdf_lines(buf):
    """(text, left edge) of every printed line."""
    out = []
    for page in pdfium.PdfDocument(buf.getvalue()):
        tp = page.get_textpage()
        for i in range(tp.count_rects()):
            left, bottom, right, top = tp.get_rect(i)
            out.append((tp.get_text_bounded(left, bottom, right, top).strip().replace("\xa0", " "), left))
    return out


def check_pdf(buf, names):
    lines = pdf_lines(buf)
    for name in names:
        at = next(i for i, (t, _) in enumerate(lines) if t.startswith(f"if {name} < 7"))
        left = lines[at][1]
        body = next((t, x) for t, x in lines[at + 1:] if "print(" in t)
        assert body[0].startswith("print(") and body[1] > left + 8, (name, lines[at], body)
        print("PASS pdf", name)


def check_docx(buf, names):
    paragraphs = [p.text for p in docx.Document(io.BytesIO(buf.getvalue())).element.body.iter(docx.oxml.ns.qn("w:p"))]
    for name in names:
        assert any(f'if {name} < 7:\n    print("A&B")\nelse:\n    print("no")' in t for t in paragraphs), name
        print("PASS docx", name)


check_pdf(build_konspekt_pdf(LESSON, "Таджикский"), ("a1", "b2", "c3"))
check_pdf(build_test_pdf(TEST), ("d4", "e5"))
check_docx(build_konspekt_docx(LESSON, "Таджикский"), ("a1", "b2", "c3"))
check_docx(build_test_docx(TEST), ("d4", "e5"))
