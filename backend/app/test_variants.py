"""Paper variants of one test: shuffled questions and options, an answer sheet
and one key for all variants. No AI call: the questions are the teacher's own.
Printing again gives the same variants, so keys printed earlier stay right.
"""

from __future__ import annotations

import io
import random
import re

from docx.shared import Cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import KeepTogether, PageBreak, Spacer, Table, TableStyle

from app import assessment_design as pdf
from app import assessment_design_docx as word
from app.assessment_design import LETTERS, _TAGS, _key_answer, _language
from app.export_builder import Paragraph
from app.konspekt_design import INK, MUTED, WIDTH, _Style, new_doc

# "All of the above", "A and B": these only make sense in their own place.
_FIXED_OPTION = re.compile(
    r"^\W*(ҳама|ҳеҷ|все|всё|ничего|ни од|none|all\b|both|neither|оба|обе|ҳарду)|перечислен|вышеуказан|"
    r"номбаршуда|дар боло|of the above|^\W*[A-FА-Е]\s*(?:ва|и|and|,)\s*[A-FА-Е]\W*$", re.I)
_LETTER_REF = re.compile(
    r"(?:ҷавоб\w*|вариант\w*|ответ\w*|пункт\w*|option|answer)\s*[«\"(]?\s*[A-FА-Е]\b(?!\w)|\b[A-F]\)", re.I)
_LINKED = re.compile(r"саволи (?:гузашта|қабл)|предыдущ\w+ (?:вопрос|задач|задан)|previous question", re.I)

UI = {
    "Русский": dict(variant="Вариант", sheet="ЛИСТ ОТВЕТОВ", open="письменно на листе теста",
                    hint="Закрасьте кружок с буквой правильного ответа.",
                    hint_multi="В вопросах со знаком * может быть несколько ответов.",
                    key="Ключи ко всем вариантам", keyhint="Лист для учителя — не выдавайте ученикам.",
                    source="№ в тесте"),
    "Таджикский": dict(variant="Варианти", sheet="ВАРАҚАИ ҶАВОБҲО", open="хаттӣ дар варақаи тест",
                       hint="Доирачаи ҳарфи ҷавоби дурустро ранг кунед.",
                       hint_multi="Дар саволҳои бо аломати * якчанд ҷавоб шуданаш мумкин аст.",
                       key="Калиди ҳамаи вариантҳо", keyhint="Варақаи муаллим — ба хонандагон надиҳед.",
                       source="№ дар тест"),
    "English": dict(variant="Variant", sheet="ANSWER SHEET", open="in writing on the test paper",
                    hint="Fill in the circle with the letter of the correct answer.",
                    hint_multi="Questions marked * can have more than one answer.",
                    key="Keys to all variants", keyhint="Teacher's sheet — do not hand out to students.",
                    source="No. in the test"),
}
UI["Английский"] = UI["English"]


def _questions(content: dict) -> list[dict]:
    return [q for q in (content.get("questions") or []) if isinstance(q, dict)]


def order(questions: list[dict], variant: int) -> list[int]:
    """Original indexes in the order they are printed. Variant 1 is the test
    as it is; open questions stay after the closed ones in the others."""
    n = len(questions)
    plain = list(range(n))
    if variant <= 1 or any(_LINKED.search(str(q.get("question") or "")) for q in questions):
        return plain
    closed = [i for i in plain if questions[i].get("type") != "open_ended"]
    opened = [i for i in plain if questions[i].get("type") == "open_ended"]
    earlier = [order(questions, v) for v in range(1, variant)]
    best = None
    for attempt in range(60):  # the shuffle that repeats the fewest places
        rng = random.Random(f"{variant}:{n}:{attempt}")
        a, b = closed[:], opened[:]
        rng.shuffle(a)
        rng.shuffle(b)
        same = sum(x == y for other in earlier for x, y in zip(a + b, other))
        if best is None or same < best[0]:
            best = (same, a + b)
        if same == 0:
            break
    return best[1]


def _places(index: int, n: int, variant: int) -> list[int]:
    """An order of options that keeps no option where another variant has it
    (as far as the number of options allows)."""
    if variant <= 1:
        return list(range(n))
    earlier = [_places(index, n, v) for v in range(1, variant)]
    best = None
    for attempt in range(40):
        row = list(range(n))
        random.Random(f"{index}:{n}:{variant}:{attempt}").shuffle(row)
        same = sum(x == y for other in earlier for x, y in zip(row, other))
        if best is None or same < best[0]:
            best = (same, row)
        if same == 0:
            break
    return best[1]


def _shuffled(q: dict, index: int, variant: int) -> dict:
    options = list(q.get("options") or [])
    texts = [str(q.get(k) or "") for k in ("question", "explanation")]
    if (variant <= 1 or len(options) < 3 or q.get("type") in ("true_false", "open_ended")
            or any(_FIXED_OPTION.search(str(o)) for o in options)
            or any(_LETTER_REF.search(t) for t in texts)):
        return dict(q)
    places = _places(index, len(options), variant)
    out = {**q, "options": [options[i] for i in places]}
    if isinstance(q.get("correct_index"), int) and 0 <= q["correct_index"] < len(options):
        out["correct_index"] = places.index(q["correct_index"])
    if isinstance(q.get("correct_indices"), list):
        out["correct_indices"] = sorted(
            places.index(int(i)) for i in q["correct_indices"]
            if isinstance(i, (int, float)) and 0 <= int(i) < len(options))
    return out


def make(content: dict, variant: int) -> dict:
    questions = _questions(content)
    placed = order(questions, variant)
    return {**content, "questions": [_shuffled(questions[i], i, variant) for i in placed],
            "_source": placed}


def _tag(content: dict, variant: int) -> str:
    language = _language(content)
    return f"{_TAGS.get(language, _TAGS['Русский'])['test']} · {_ui(language)['variant'].upper()} {variant}"


def _ui(language: str) -> dict:
    return UI.get(language, UI["Русский"])


def _letters(q: dict) -> list[str]:
    return [] if q.get("type") == "open_ended" else list(LETTERS[:len(q.get("options") or [])])


def _short_key(q: dict, ui: dict) -> str:
    return "✎" if q.get("type") == "open_ended" else _key_answer(q, ui).split(" · ")[0]


# ── PDF ──────────────────────────────────────────────────────────────

class _Bubbles(pdf.Flowable):
    """'7*  (A) (B) (C) (D)' — one question of the answer sheet."""

    def __init__(self, number: int, q: dict, s: _Style, open_text: str, width: float):
        super().__init__()
        self.number, self.q, self.s, self.open_text = number, q, s, open_text
        self.width, self.height = width, 25

    def draw(self):
        c, s = self.canv, self.s
        c.setFillColor(HexColor(INK))
        c.setFont(s.bold, 11)
        star = "*" if self.q.get("type") == "multiple_select" else ""
        c.drawRightString(26, 8, f"{self.number}{star}")
        letters = _letters(self.q)
        if not letters:
            c.setFont(s.body, 8.5)
            c.setFillColor(HexColor(MUTED))
            c.drawString(38, 9, self.open_text)
            return
        c.setLineWidth(0.9)
        for j, letter in enumerate(letters):
            x = 47 + j * 27
            c.setStrokeColor(HexColor("#8A95A5"))
            c.circle(x, 12, 9, stroke=1, fill=0)
            c.setFillColor(HexColor(MUTED))
            c.setFont(s.body, 9)
            c.drawCentredString(x, 8.8, letter)


def _sheet(content: dict, variant: int, s: _Style) -> list:
    ui = _ui(_language(content))
    questions = content["questions"]
    story, _ = pdf._start({**content, "description": ""}, f"{ui['sheet']} · {ui['variant'].upper()} {variant}",
                          _TAGS.get(_language(content), _TAGS["Русский"])["questions"], len(questions), s)
    hint = ui["hint"]
    if any(q.get("type") == "multiple_select" for q in questions):
        hint += " " + ui["hint_multi"]
    story.append(Paragraph(hint, s.p(9.5, color=MUTED, after=10)))
    cols = 2
    half = (len(questions) + 1) // 2
    width = WIDTH / cols
    rows = [[_Bubbles(r + c * half + 1, questions[r + c * half], s, ui["open"], width - 6)
             if r + c * half < len(questions) else "" for c in range(cols)] for r in range(half)]
    if rows:
        table = Table(rows, colWidths=[width] * cols)
        table.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                                   ("LINEBELOW", (0, 0), (-1, -1), 0.4, HexColor("#E4E6EB"))]))
        story.append(table)
    return story


def build_pdf(content: dict, count: int, sheet: bool) -> io.BytesIO:
    s = _Style("general")
    language = _language(content)
    ui = _ui(language)
    tags = _TAGS.get(language, _TAGS["Русский"])
    variants = [make(content, v) for v in range(1, count + 1)]
    buf = io.BytesIO()
    doc = new_doc(buf, content, s)
    story: list = []
    for v, item in enumerate(variants, 1):
        head, tui = pdf._start(item, _tag(content, v), tags["questions"], len(item["questions"]), s)
        story += head + pdf.question_story(item["questions"], tui, s) + [PageBreak()]
        if sheet:
            story += _sheet(item, v, s) + [PageBreak()]
    tui = pdf._test_ui(language)
    story += [Paragraph(ui["key"], s.p(18, s.head, INK, 23, after=2)),
              Paragraph(ui["keyhint"], s.p(9, color=MUTED, after=10))]
    head = s.p(9, s.bold, s.accent)
    rows = [[Paragraph(tui["col_no"], head)] + [Paragraph(f"{ui['variant']} {v}", head) for v in range(1, count + 1)]]
    for i in range(len(variants[0]["questions"])):
        rows.append([Paragraph(str(i + 1), s.p(10, s.bold))] + [
            Paragraph(f"<b>{_short_key(x['questions'][i], tui).replace('✎', '—')}</b>"
                      f"&nbsp;&nbsp;<font size=\"8\" color=\"{MUTED}\">({ui['source']}: {x['_source'][i] + 1})</font>",
                      s.p(10.5, s.body, s.accent)) for x in variants])
    key = Table(rows, colWidths=[32] + [(WIDTH - 32) / count] * count, repeatRows=1)
    key.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(s.tint)),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, HexColor("#D5DCE5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    story.append(key)
    doc.build(story)
    buf.seek(0)
    return buf


# ── Word ─────────────────────────────────────────────────────────────

def _table(doc, rows: int, widths: list[float]):
    table = doc.add_table(rows=rows, cols=len(widths))
    table.autofit = False
    word._fix_widths(table, widths)
    return table


def build_docx(content: dict, count: int, sheet: bool) -> io.BytesIO:
    language = _language(content)
    s = word._Style("general", language)
    ui, tui = _ui(language), word._test_ui(language)
    tags = _TAGS.get(language, _TAGS["Русский"])
    variants = [make(content, v) for v in range(1, count + 1)]
    doc = None
    for v, item in enumerate(variants, 1):
        doc, _ = word._start(item, _tag(content, v), tags["questions"], len(item["questions"]), s, doc)
        word.question_body(doc, item["questions"], tui, s)
        doc.add_page_break()
        if not sheet:
            continue
        word._start({**item, "description": ""}, f"{ui['sheet']} · {ui['variant'].upper()} {v}",
                    tags["questions"], len(item["questions"]), s, doc)
        hint = ui["hint"]
        if any(q.get("type") == "multiple_select" for q in item["questions"]):
            hint += " " + ui["hint_multi"]
        word._run(word._para(doc, after=8, before=4), hint, s, s.size - 1.5, False, word.MUTED)
        n, half = len(item["questions"]), (len(item["questions"]) + 1) // 2
        table = _table(doc, half, [1.2, 7.5, 1.2, 7.5])
        for i, q in enumerate(item["questions"]):
            row, col = i % half, (i // half) * 2
            star = "*" if q.get("type") == "multiple_select" else ""
            for c, text in ((col, f"{i + 1}{star}"),
                            (col + 1, "    ".join(f"○ {x}" for x in _letters(q)) or ui["open"])):
                cell = table.cell(row, c)
                word._clear_cell(cell)
                word._run(word._cell_para(cell, 4), text, s, s.size + (0.5 if c == col or _letters(q) else -2),
                          c == col, word.INK if c == col else word.MUTED)
        doc.add_page_break()
    word._run(word._para(doc, after=2), ui["key"], s, 18, False, word.INK, s.head)
    word._run(word._para(doc, after=8), ui["keyhint"], s, s.size - 1.5, False, word.MUTED)
    total = len(variants[0]["questions"])
    table = _table(doc, total + 1, [1.2] + [(word.WIDTH_CM - 1.2) / count] * count)
    for c in range(count + 1):
        cell = table.cell(0, c)
        word._clear_cell(cell)
        word._set_cell_shading(cell, s.tint)
        word._run(word._cell_para(cell, 0), f"{ui['variant']} {c}" if c else tui["col_no"], s, s.size - 1.5, True, s.accent)
    for i in range(total):
        for c in range(count + 1):
            cell = table.cell(i + 1, c)
            word._clear_cell(cell)
            word._borders(cell, "D5DCE5", "4")
            p = word._cell_para(cell, 0)
            if not c:
                word._run(p, str(i + 1), s, s.size - 1, True, word.INK)
                continue
            item = variants[c - 1]
            word._run(p, _short_key(item["questions"][i], tui).replace("✎", "—"), s, s.size - 0.5, True, s.accent)
            word._run(p, f"   ({ui['source']}: {item['_source'][i] + 1})", s, s.size - 3, False, word.MUTED)
    word._typeset_math_runs(doc)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
