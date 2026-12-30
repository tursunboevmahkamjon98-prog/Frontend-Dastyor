"""Slides composed by the model itself.

After the lesson is written, a second short request (about 1300 tokens in,
1500 out, a second or two) lets the model act as art director: it invents a motif for the
topic, chooses the colours and typefaces and says, slide by slide, which
planes and lines to draw and where the title, the text and the main content
stand. Nothing is picked from ready-made templates.

This module writes that request, keeps only what can be drawn from the
answer, and draws it. The model has the taste, the code has the ruler: text
is measured before drawing, areas that collide or do not hold their text are
moved or enlarged, a plane or line that would make text hard to read is left
out. A slide that still cannot be set goes to deck_styles, in the same
colours, so a bad answer never costs the teacher a slide.
"""

from __future__ import annotations

import re
from dataclasses import replace

from app import deck_styles as st
from app.deck_styles import Box

# All of them have the Tajik letters.
FONTS = ("Segoe UI", "Cambria", "Calibri", "Arial", "Tahoma", "Times New Roman")
SHEET_W, SHEET_H = 100.0, 56.25
UNIT = st.W / SHEET_W
MAX_TOKENS = 3500   # an answer takes 1300-1900
HOWS = {"rows": 0, "columns": 1, "blocks": 3, "numbers": 4}
STEPS = {"columns": 0, "path": 1, "down": 2, "blocks": 0, "rows": 2, "numbers": 0}
TABLES = {"ruled": 0, "filled": 1, "bands": 2}


# --- the request ---------------------------------------------------------------

def _main_of(sd: dict) -> str:
    visual = sd.get("visual") or {}
    data = visual.get("data") or {}
    kind = visual.get("type")
    if kind == "table":
        return f"table of {len(data.get('headers') or [])} columns and {len(data.get('rows') or []) + 1} rows"
    if kind == "comparison":
        return f"comparison of {len(data.get('items') or [])} things by {len(data.get('criteria') or [])} criteria"
    if kind == "process":
        return f"{len(data.get('steps') or [])} steps"
    if kind == "chart":
        return "chart"
    if kind == "figure":
        return "diagram with 2-3 phrases"
    if sd.get("code"):
        return "program code"
    n = len(sd.get("bullet_points") or [])
    return "one strong sentence" if n <= 1 else f"{n} short phrases"


SYSTEM = "You are an art director of printed books and exhibitions. Return only one valid JSON object."


def prompt(content: dict, subject: str, grade: str) -> str:
    slides = "\n".join(
        f"{i}. {sd.get('title')} | main: {_main_of(sd)} | text: {len(str(sd.get('body') or ''))} letters"
        for i, sd in enumerate(content["slides"], 1))
    return f"""Design the slides of one lesson: "{content.get('title')}" ({subject}, {grade}).
Nothing is given to you ready-made: colours, planes, lines and the place of everything are yours, and they must come from this topic, so that another lesson would never look like this one.

Taste: serious, adult, calm, like a good museum or a science magazine. A deep dark background in the hue of the topic (not plain black or grey), light text, one accent colour. Flat planes and thin lines only. Nothing childish, no ornament.

The slide is a sheet 100 wide and 56 high; x goes right, y goes down.
Deck: "idea" the motif in 6 words, "bg" background colour, "ink" text colour, "accent" one colour, "head" title font and "body" text font from: {", ".join(FONTS)}.
Then "cover" and "slides" (every slide in order), each an object:
"s": 1 to 6 shapes, drawn first, each [kind, colour, x, y, w, h]; kind is "plane" (a filled rectangle, may run off the edge) or "line" (w or h is 0.2 to 0.6)
"t": title area [x, y, w, h, align], align l, c or r
"x": area of the explaining text [x, y, w, h, align]
"m": area of the main content [x, y, w, h] (on the cover: the list of the lesson parts, or leave "m" out)
"bg": only when this slide has another background
"how": how the main content is set out: phrases "rows", "columns", "numbers" or "blocks"; steps "path", "down" or "columns"; a table "ruled", "filled" or "bands"

Rules: areas never overlap and stay inside x 5..95, y 4..52. Main content is at least 50 wide and 24 high, a table, steps or chart 55 wide. A title area is at least 28 wide and 8 high. A text area is at least 28 wide and 9 high. Text lies on one plane, not across an edge, and no line runs through it.
Be bold, a timid design is a failure:
- colours: "bg" clearly shows its hue; planes are clearly lighter, deeper or of another hue than what they lie on, so that they are seen from the last row; 2 or 3 slides stand on another "bg"; on 2 slides a large plane is the accent colour itself
- the accent comes from the topic too: gold and orange are worn out, take them only if the lesson is about gold, sun or fire
- planes: on most slides one plane covers a third to two thirds of the sheet, at the left, right, top, bottom or as a wide band
- the title moves: left column, right column, bottom, centre, top; never the same place on two slides in a row. On the cover it is very large (area at least 60 wide, 22 high)
- the motif grows and changes from slide to slide with the content, like the pages of one book

Slides:
{slides}

JSON only, no spaces: {{"idea":"","bg":"#","ink":"#","accent":"#","head":"","body":"","cover":{{"s":[],"t":[],"x":[],"m":[]}},"slides":[{{"s":[["plane","#",0,0,30,56]],"t":[5,6,22,16,"l"],"x":[36,6,58,10,"l"],"m":[36,19,58,32],"how":"rows"}}]}}"""


# --- the answer ------------------------------------------------------------------

def _hex(value) -> str | None:
    value = str(value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", value):
        value = "#" + "".join(c * 2 for c in value[1:])
    return value.upper() if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else None


def _numbers(value, n: int) -> list[float] | None:
    if not isinstance(value, list) or len(value) < n:
        return None
    out = []
    for v in value[:n]:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) > 400:
            return None
        out.append(round(float(v), 2))
    return out


def _area(value) -> list | None:
    box = _numbers(value, 4)
    if box is None:
        return None
    x, y = max(3.0, min(box[0], 90.0)), max(3.0, min(box[1], 50.0))
    w, h = min(box[2], 97.0 - x), min(box[3], 53.0 - y)
    if w < 12 or h < 3:
        return None
    align = value[4] if len(value) > 4 and value[4] in ("l", "c", "r") else "l"
    return [x, y, round(w, 2), round(h, 2), align]


def _page(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    out: dict = {"s": []}
    for shape in raw.get("s") if isinstance(raw.get("s"), list) else []:
        if not isinstance(shape, list) or len(shape) < 6 or shape[0] not in ("plane", "line"):
            continue
        color, box = _hex(shape[1]), _numbers(shape[2:6], 4)
        if not color or not box:
            continue
        x, y = max(0.0, box[0]), max(0.0, box[1])
        w, h = min(box[0] + box[2], SHEET_W) - x, min(box[1] + box[3], SHEET_H) - y
        if h > SHEET_H - y - .5:   # "56 high" means to the bottom edge
            h = SHEET_H - y
        if w >= .1 and h >= .1:
            out["s"].append([color, round(x, 2), round(y, 2), round(w, 2), round(h, 2)])
    out["s"] = out["s"][:8]
    for key in ("t", "x", "m"):
        if area := _area(raw.get(key)):
            out[key] = area
    if bg := _hex(raw.get("bg")):
        out["bg"] = bg
    if isinstance(raw.get("how"), str):
        out["how"] = raw["how"][:10]
    return out if "t" in out else None


def lum(c: str) -> float:
    v = [x / 255 for x in st.dd._tuple(c)]
    v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contrast(a: str, b: str) -> float:
    a, b = sorted((lum(a), lum(b)))
    return (b + .05) / (a + .05)


def _darker(c: str, limit: float) -> str:
    while lum(c) > limit:
        c = st.mix(c, "#000000", .12)
    return c


def _readable(c: str, bg: str, need: float, toward: str = "#FFFFFF") -> str:
    for _ in range(12):
        if contrast(c, bg) >= need:
            break
        c = st.mix(c, toward, .15)
    return c


def clean(raw, slide_count: int) -> dict | None:
    """The drawable part of the model's answer, or None when there is too little of it."""
    if not isinstance(raw, dict):
        return None
    bg, accent = _hex(raw.get("bg")), _hex(raw.get("accent"))
    slides = [_page(x) for x in raw.get("slides")] if isinstance(raw.get("slides"), list) else []
    if not bg or not accent or sum(x is not None for x in slides) * 2 < slide_count:
        return None
    bg = _darker(bg, .03)
    fonts = [raw.get(k) if raw.get(k) in FONTS else "Segoe UI" for k in ("head", "body")]
    cover = _page(raw.get("cover"))
    for page in [cover, *slides]:
        if not page:
            continue
        if "bg" in page:
            page["bg"] = _darker(page["bg"], .06)
        floor = page.get("bg", bg)
        for shape in page["s"]:   # a plane nobody can see is no plane
            for _ in range(10):
                if contrast(shape[0], floor) >= 1.28:
                    break
                shape[0] = st.mix(shape[0], accent, .08)
    return {"idea": str(raw.get("idea") or "")[:120], "bg": bg, "ink": _readable(_hex(raw.get("ink")) or "#F2F4F6", bg, 11),
            "accent": _readable(accent, bg, 5), "head": fonts[0], "body": fonts[1],
            "cover": cover, "slides": slides[:slide_count]}


# --- the drawing --------------------------------------------------------------------

class Sheet:
    """One slide while it is being set: its planes, and the text placed so far."""

    def __init__(self, k, page: dict):
        self.k, self.d = k, k.d
        self.bg = page.get("bg") or k.d.bg
        self.shapes = [(c, Box(x * UNIT, y * UNIT, w * UNIT, h * UNIT)) for c, x, y, w, h in page["s"]]
        self.taken: list[Box] = []

    def under(self, box: Box) -> list[str]:
        """Every colour that lies behind a box."""
        cuts_x = sorted({box.x, box.x + box.w, *(v for _, s in self.shapes for v in (s.x, s.x + s.w) if box.x < v < box.x + box.w)})
        cuts_y = sorted({box.y, box.y + box.h, *(v for _, s in self.shapes for v in (s.y, s.y + s.h) if box.y < v < box.y + box.h)})
        found = []
        for a, b in zip(cuts_x, cuts_x[1:]):
            for c, e in zip(cuts_y, cuts_y[1:]):
                x, y, top = (a + b) / 2, (c + e) / 2, self.bg
                for color, s in self.shapes:
                    if s.x <= x <= s.x + s.w and s.y <= y <= s.y + s.h:
                        top = color
                if top not in found:
                    found.append(top)
        return found

    def settle(self, box: Box, whole: bool = False) -> None:
        """Takes away what would spoil text in this box: thin lines through it and
        planes of clashing colours; with whole, also a plane that ends inside it."""
        if whole:
            for shape in list(self.shapes):
                q = shape[1]
                inside = q.x <= box.x + .1 and q.y <= box.y + .1 and q.x + q.w >= box.x + box.w - .1 and q.y + q.h >= box.y + box.h - .1
                core = Box(box.x + .15, box.y + .15, box.w - .3, box.h - .3)
                if not inside and _meet(q, core):
                    self.shapes.remove(shape)
        hit = [s for s in self.shapes if _meet(s[1], box)]
        for shape in hit:
            if min(shape[1].w, shape[1].h) < .3:
                self.shapes.remove(shape)
        for shape in [s for s in reversed(self.shapes) if _meet(s[1], box)]:
            behind = self.under(box)
            if min(max(contrast(ink, c) for ink in (self.d.ink, "#10141A")) for c in behind) >= 4.5 and self._ink(behind):
                return
            self.shapes.remove(shape)

    def _ink(self, behind: list[str]) -> str | None:
        return next((ink for ink in (self.d.ink, "#10141A") if all(contrast(ink, c) >= 4.5 for c in behind)), None)

    def tone(self, box: Box):
        """The deck's design for text standing in this box."""
        behind = self.under(box)
        ink = self._ink(behind) or self.d.ink
        bg = max(behind, key=lum) if lum(ink) > .3 else min(behind, key=lum)
        accent = self.d.accent if all(contrast(self.d.accent, c) >= 3.6 for c in behind) else ink
        muted = _readable(st.mix(ink, bg, .3), bg, 4.8, ink)
        return replace(self.d, bg=bg, ink=ink, muted=muted, accent=accent, on_accent="#10141A" if lum(accent) > .2 else "#FFFFFF",
                       accent_soft=st.mix(bg, ink, .08), hairline=st.mix(bg, ink, .26))

    def free(self, box: Box) -> bool:
        return not any(_meet(box, x) for x in self.taken)

    def paint(self, slide) -> None:
        st.dd_bg(slide, self.bg)
        for color, s in self.shapes:
            st.rect(slide, s.x, s.y, s.w, s.h, color)


def _meet(a: Box, b: Box, gap: float = 0.0) -> bool:
    return a.x < b.x + b.w + gap and b.x < a.x + a.w + gap and a.y < b.y + b.h + gap and b.y < a.y + a.h + gap


def _boxed(area) -> tuple[Box, object]:
    x, y, w, h, align = area
    return Box(x * UNIT, y * UNIT, w * UNIT, h * UNIT), {"l": st.LEFT, "c": st.CENTER, "r": st.RIGHT}[align]


def _down_to(box: Box, others: list[Box], limit: float = 6.95) -> float:
    """How far down a box may grow before it meets another one."""
    below = [o.y for o in others if o.y >= box.y + .05 and o.x < box.x + box.w and box.x < o.x + o.w]
    return min([limit, *(y - .15 for y in below)])


def _set(s: str, box: Box, others: list[Box], sizes, bold=False):
    """Text measured in its area, which grows downwards if it has to: (size, used box)."""
    if not s:
        return sizes[0], Box(box.x, box.y, box.w, 0)
    for h in (min(box.h, 7.0 - box.y), _down_to(box, others) - box.y):
        got = st.fit(s, box.w, h, sizes, bold=bold)
        if got:
            return got[0], Box(box.x, box.y, box.w, got[1])
    return None


_TITLE = (54, 48, 44, 40, 36, 33, 30, 27, 24, 22, 20)
_TEXT = (24, 22, 21, 20, 19, 18, 17, 16)


def _statement(s: str, box: Box, d):
    for pt in (54, 48, 44, 40, 36, 32, 29, 26, 24, 22, 20, 18):
        got = st.fit(s, box.w, box.h, (pt,), bold=True)
        if got:
            break
    else:
        return None

    def draw(slide):
        st.text(slide, box.x - .1, box.y, box.w + .1, got[1], s, pt, d.ink, d, True)
    draw.pt = pt
    return draw


def _moved(build, dx: float):
    """The chart builder always starts at the left margin; its shapes are moved after drawing."""
    def draw(slide):
        before = len(slide.shapes)
        build(slide)
        for shape in list(slide.shapes)[before:]:
            shape.left += st.Inches(dx)
    draw.pt = 20
    return draw


def _block(sd, points, box: Box, k, d, how: str, kind: str):
    from app import export_builder as eb
    if kind == "chart":
        visual = sd["visual"]
        h = eb._estimate_pptx_visual_height(visual)
        if not h or h > box.h + .3 or box.w < 5:
            return None
        return _moved(lambda slide: eb._pptx_visual_block(slide, box.y, box.w, visual, *(st.dd._rgb(c) for c in (d.accent, d.accent_soft, d.ink))),
                      box.x - .9)
    if kind == "statement":
        return _statement(points[0], box, d)
    turn = (TABLES if kind in ("table", "comparison") else STEPS if kind == "process" else HOWS).get(how, 0)
    return st._main(sd, points, box, k, d, turn, split=how != "blocks")


def draw(slide, k, sd: dict, i: int, points: list[str], title: str, body: str, note: str,
         image_path: str | None, credit: str) -> str | None:
    """Draws the slide as the model composed it; None (and nothing drawn) if that cannot be done well."""
    pages = k.plan["slides"]
    page = pages[i] if i < len(pages) else None
    if not page or "m" not in page:
        return None
    visual = sd.get("visual") or {}
    kind = visual.get("type") or ("code" if sd.get("code") else "picture" if image_path else "list")
    how, top = page.get("how", ""), ""
    if visual or sd.get("code"):
        top = " · ".join(points)
        top = points[0] if len(top) > 80 else top
    elif not image_path and len(points) <= 1 and not any("$" in str(p) for p in sd.get("bullet_points") or []):
        kind = "statement"
        if not points:
            points, body = [body or title], ""

    sheet = Sheet(k, page)
    (t_box, t_al), (m_box, _) = _boxed(page["t"]), _boxed(page["m"])
    x_box, x_al = _boxed(page["x"]) if "x" in page else (None, t_al)
    say = [s for s in (top, body) if s]
    if say and x_box is None:
        return None
    areas = [b for b in (t_box, x_box if say else None, m_box) if b]
    got = _set(title, t_box, [b for b in areas if b is not t_box], _TITLE[3:], bold=True)
    if got is None:
        return None
    t_pt, t_used = got

    def explain(most: int, main: Box | None):
        """The heading phrase and the explanation, one under the other in the text area."""
        if not say:
            return [], None
        others = [t_used] + ([main] if main else [])
        room = max(x_box.h, _down_to(x_box, others) - x_box.y)
        a = st.fit(top, x_box.w, room, [p for p in _TEXT if p <= most], bold=True) if top else (0, 0.0)
        b = a and st.fit(body, x_box.w, room - a[1], [p for p in _TEXT if p <= most]) if body else (0, 0.0)
        if not a or not b:
            return None
        return [(top, a, True), (body, b, False)], Box(x_box.x, x_box.y, x_box.w, a[1] + b[1])

    best = None
    # The model's own area first, then the same area widened, then a place below the texts.
    wide = Box(m_box.x, m_box.y, 12.75 - m_box.x, m_box.h)
    for attempt in range(3):
        for most in (24, 20, 18):
            base = m_box if attempt == 0 else wide
            told = explain(most, base if attempt < 2 else None)
            if told is None:
                continue
            parts, x_used = told
            placed = [t_used] + ([x_used] if x_used else [])
            if x_used and _meet(t_used, x_used):
                continue
            if attempt == 2:
                left = min(b.x for b in placed)
                base = Box(left, max(b.y + b.h for b in placed) + .3, 12.75 - left, 1)
            above = [b.y + b.h + .25 for b in placed if b.x < base.x + base.w and base.x < b.x + b.w and b.y < base.y + .3]
            y = max([base.y, *above])
            beside = [b for b in placed if _meet(b, Box(base.x, y, base.w, 1.0))]
            if beside:
                continue
            end = _down_to(Box(base.x, y, base.w, 0), placed, 6.85)
            low = st.fit(note, base.w, .9, (20, 18, 17, 16), bold=True) if note else (18, 0.0)
            for h in dict.fromkeys((min(base.y + base.h, end) - y, end - y)):
                down = low[1] + .3 if note and low else 0
                inner = Box(base.x, y, base.w, h - down)
                if inner.h < 1.2:
                    continue
                body_box = Box(inner.x, inner.y, inner.w * .5 - .3, inner.h) if image_path else inner
                trial = Sheet(k, page)
                for b in placed:   # no edge of a plane may run through a text
                    trial.settle(b, whole=True)
                trial.settle(Box(inner.x, inner.y, inner.w, h), whole=True)
                for b in placed:   # a plane taken away may uncover another one
                    trial.settle(b)
                d = trial.tone(Box(inner.x, inner.y, inner.w, h))
                block = _block(sd, points, body_box, k, d, how, kind)
                if block is None:
                    continue
                size = getattr(block, "pt", 20) - (0, 1.5, 4)[attempt]
                if best is None or size > best[0]:
                    best = size, block, parts, x_used, inner, low if down else None, trial, d
                if size >= 20:
                    break
            if best and best[0] >= 20:
                break
        if best and best[0] >= 20:
            break
    if best is None or getattr(best[1], "pt", 20) < 16 or any(_meet(best[4], b) for b in [t_used] + ([best[3]] if best[3] else [])):
        return None

    _, block, parts, x_used, inner, low, sheet, d = best
    sheet.taken = [t_used, inner] + ([x_used] if x_used else [])
    sheet.paint(slide)
    td = sheet.tone(t_used)
    st.text(slide, t_used.x - .1, t_used.y, t_used.w + .1, t_used.h, title, t_pt, td.ink, td, True, t_al)
    if x_used:
        xd, y = sheet.tone(x_used), x_used.y
        for s, (pt, h), strong in parts:
            if s:
                st.text(slide, x_used.x - .1, y, x_used.w + .1, h, s, pt, xd.accent if strong else xd.muted, xd, align=x_al, bold=strong)
                y += h
    block(slide)
    if image_path:
        half = inner.w * .5
        st._photo(slide, image_path, Box(inner.x + inner.w - half, inner.y, half, inner.h - .45), credit, d)
    if low:
        st.rule(slide, inner.x, inner.y + inner.h + .08, inner.w, d.hairline)
        st.text(slide, inner.x - .1, inner.y + inner.h + .15, inner.w + .1, low[1], note, low[0], d.accent, d, bold=True)
    _number(slide, sheet, str(i + 1))
    return str(kind)


def _number(slide, sheet: Sheet, s: str) -> None:
    for x, align in ((12.2, st.RIGHT), (.45, st.LEFT)):
        box = Box(x, 7.02, .7, .3)
        if sheet.free(box) and not any(min(q.w, q.h) < .3 and _meet(q, box) for _, q in sheet.shapes):
            d = sheet.tone(box)
            st.text(slide, box.x, box.y, box.w, box.h, s, 12, d.muted, d, align=align)
            return


def cover(slide, k, title: str, desc: str, meta: str, agenda: list[str]) -> bool:
    page = k.plan.get("cover")
    if not page:
        return False
    sheet = Sheet(k, page)
    t_box, t_al = _boxed(page["t"])
    x_box, x_al = _boxed(page["x"]) if "x" in page else (None, t_al)
    m_box = _boxed(page["m"])[0] if "m" in page else None
    others = [b for b in (x_box if desc else None, m_box) if b]
    got = _set(title, t_box, others, (96, 88, 80, 72, 66) + _TITLE[:8], bold=True)
    if got is None:
        return False
    placed, say = [got[1]], None
    if desc and x_box:
        y = x_box.y
        if _meet(got[1], x_box, .1):   # a long title pushes the description down
            y = got[1].y + got[1].h + .2
        x_box = Box(x_box.x, y, x_box.w, x_box.h)
        say = _set(desc, x_box, [m_box] if m_box else [], (26,) + _TEXT)
        if say is None or _meet(say[1], got[1]):
            return False
        placed.append(say[1])
    parts = []
    if m_box and agenda and not any(_meet(m_box, b) for b in placed):
        flat = m_box.w / max(1, m_box.h) > 5
        n = min(4, len(agenda)) if flat else len(agenda)
        for j, item in enumerate(agenda[:n]):
            cell = Box(m_box.x + m_box.w / n * j, m_box.y, m_box.w / n - .3, m_box.h) if flat else \
                Box(m_box.x, m_box.y + m_box.h / n * j, m_box.w, m_box.h / n)
            size = st.fit(item, cell.w - (0 if flat else .55), cell.h, (22, 20, 18, 17, 16, 15, 14))
            if size is None:
                parts = []
                break
            parts.append((item, cell, size))
        if parts:
            pt = min(size[0] for _, _, size in parts)
            parts = [(item, cell, st.fit(item, cell.w - (0 if flat else .55), cell.h, (pt,))) for item, cell, _ in parts]
            placed.append(m_box)
    for b in placed * 2:   # a plane taken away may uncover another one
        sheet.settle(b)
    sheet.taken = placed
    sheet.paint(slide)
    td = sheet.tone(got[1])
    st.text(slide, got[1].x - .1, got[1].y, got[1].w + .1, got[1].h, title, got[0], td.ink, td, True, t_al)
    if say:
        d = sheet.tone(say[1])
        st.text(slide, say[1].x - .1, say[1].y, say[1].w + .1, say[1].h, desc, say[0], d.muted, d, align=x_al)
    for j, (item, cell, (pt, h)) in enumerate(parts):
        d = sheet.tone(cell)
        shift = 0 if flat else .55
        if not flat:
            st.text(slide, cell.x - .1, cell.y, .6, h, str(j + 1), pt, d.accent, d, True)
        st.text(slide, cell.x - .1 + shift, cell.y, cell.w - shift + .1, h, item, pt, d.ink if not flat else d.muted, d)
    if meta:
        w = min(6.0, len(meta) * .13 + .4)
        left = got[1].x if t_al == st.LEFT else got[1].x + (got[1].w - w) / (2 if t_al == st.CENTER else 1)
        for y in (got[1].y - .55, .4, 6.75):
            box = Box(left, y, w, .4)
            if y > .2 and sheet.free(box) and not any(min(q.w, q.h) < .3 and _meet(q, box) for _, q in sheet.shapes):
                d = sheet.tone(box)
                st.text(slide, box.x - .1, box.y, box.w + .1, box.h, meta, 18, d.muted, d, align=t_al)
                break
    return True
