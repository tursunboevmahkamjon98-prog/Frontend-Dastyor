"""Draws our own .pptx as a PDF, one page per slide, without LibreOffice.

LibreOffice is not on the server (it needed more memory than the machine
has), so the preview and the PDF of a presentation came from a separate A4
document that looked nothing like the deck. This reads the finished .pptx
and draws what is in it. It knows what build_presentation_pptx produces
(flat shapes, freeforms, text boxes, pictures, bar/line/pie charts and
equations), not every file PowerPoint can make.
"""
import io
import math
import os
import re

from pptx import Presentation
from pptx.oxml.ns import qn
from reportlab.lib.colors import Color
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app import fonts
from app.logger import get_logger

logger = get_logger(__name__)

EMU = 12700.0  # per point
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# ---------------------------------------------------------------- fonts

_LIB = "/usr/share/fonts/truetype/liberation/Liberation"
# family: (Windows files, Liberation family, ascent, descent). The metrics are
# those of the real font, so lines keep their height when it is substituted.
_FAMILIES = {
    "arial": (("arial", "arialbd", "ariali", "arialbi"), "Sans", 0.905, 0.212),
    "segoe ui": (("segoeui", "segoeuib", "segoeuii", "segoeuiz"), "Sans", 1.079, 0.251),
    "times new roman": (("times", "timesbd", "timesi", "timesbi"), "Serif", 0.891, 0.216),
    "georgia": (("georgia", "georgiab", "georgiai", "georgiaz"), "Serif", 0.917, 0.219),
    "comic sans ms": (("comic", "comicbd", "comici", "comicz"), "Sans", 1.102, 0.291),
    "consolas": (("consola", "consolab", "consolai", "consolaz"), "Mono", 0.914, 0.257),
    "courier new": (("cour", "courbd", "couri", "courbi"), "Mono", 0.833, 0.300),
}
_STYLES = ("Regular", "Bold", "Italic", "BoldItalic")
_faces: dict = {}


def _register(path: str):
    name = "Deck-" + re.sub(r"\W", "", os.path.basename(path))
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, path))
    return name, pdfmetrics.getFont(name).face.charToGlyph


def _face(family: str, bold: bool, italic: bool):
    """[(font name, its glyphs), ...] in order of preference."""
    key = (family, bold, italic)
    if key not in _faces:
        win, liberation, _, _ = _FAMILIES.get(family, _FAMILIES["arial"])
        style = bold + 2 * italic
        role = "serif" if liberation == "Serif" else "sans"
        chain = []
        for path in (
            fonts._win(win[style] + ".ttf"),
            f"{_LIB}{liberation}-{_STYLES[style]}.ttf",
            fonts.font_path(role + ("_bold" if bold else "_italic" if italic else "")),
            fonts.font_path("sans_bold" if bold else "sans"),
            fonts._win("seguisym.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ):
            if path and os.path.exists(path):
                try:
                    face = _register(path)
                except Exception as e:
                    logger.warning(f"deck font {path} skipped: {e}")
                    continue
                if face not in chain:
                    chain.append(face)
        if not chain:
            raise RuntimeError("no fonts to draw a presentation with")
        _faces[key] = chain
    return _faces[key]


class _Style:
    def __init__(self, family="arial", size=18.0, bold=False, italic=False, color=None, shift=0.0):
        self.family, self.size, self.bold, self.italic = family, size, bold, italic
        self.color, self.shift = color or Color(0, 0, 0), shift
        self.ascent, self.descent = _FAMILIES.get(family, _FAMILIES["arial"])[2:]

    def but(self, **kw):
        base = dict(family=self.family, size=self.size, bold=self.bold, italic=self.italic,
                    color=self.color, shift=self.shift)
        return _Style(**{**base, **kw})

    def split(self, text):
        """The text in pieces, each with a font that has its letters."""
        chain = _face(self.family, self.bold, self.italic)
        out = []
        for ch in text:
            name = next((n for n, glyphs in chain if ord(ch) in glyphs), chain[0][0])
            if out and out[-1][0] == name:
                out[-1][1] += ch
            else:
                out.append([name, ch])
        return out


# -------------------------------------------------- text and equation boxes

class _Text:
    def __init__(self, text, style):
        self.text, self.style = text, style
        self.parts = style.split(text)
        self.w = sum(pdfmetrics.stringWidth(t, n, style.size) for n, t in self.parts)
        self.up = style.ascent * style.size + max(0, style.shift)
        self.down = style.descent * style.size + max(0, -style.shift)

    def draw(self, c, x, y):
        c.setFillColor(self.style.color)
        for name, text in self.parts:
            c.setFont(name, self.style.size)
            c.drawString(x, y + self.style.shift, text)
            x += pdfmetrics.stringWidth(text, name, self.style.size)


class _Row:
    def __init__(self, items, shift=0.0):
        self.items, self.shift = items, shift
        self.w = sum(i.w for i in items)
        self.up = max((i.up for i in items), default=0) + shift
        self.down = max((i.down for i in items), default=0) - shift

    def draw(self, c, x, y):
        for item in self.items:
            item.draw(c, x, y + self.shift)
            x += item.w


class _Fraction:
    def __init__(self, num, den, style):
        self.num, self.den, self.style = num, den, style
        self.axis, self.gap = style.size * 0.28, style.size * 0.08
        self.w = max(num.w, den.w) + style.size * 0.3
        self.up = self.axis + self.gap + num.down + num.up
        self.down = den.up + den.down + self.gap - self.axis

    def draw(self, c, x, y):
        self.num.draw(c, x + (self.w - self.num.w) / 2, y + self.axis + self.gap + self.num.down)
        self.den.draw(c, x + (self.w - self.den.w) / 2, y + self.axis - self.gap - self.den.up)
        c.setStrokeColor(self.style.color)
        c.setLineWidth(max(0.5, self.style.size * 0.05))
        pad = self.style.size * 0.08
        c.line(x + pad, y + self.axis, x + self.w - pad, y + self.axis)


class _Scripts:
    def __init__(self, base, sup, sub):
        self.base, self.sup, self.sub = base, sup, sub
        self.w = base.w + max(sup.w if sup else 0, sub.w if sub else 0)
        self.rise, self.drop = base.up * 0.42, base.up * 0.2
        self.up = max(base.up, sup.up + self.rise if sup else 0)
        self.down = max(base.down, sub.down + self.drop if sub else 0)

    def draw(self, c, x, y):
        self.base.draw(c, x, y)
        if self.sup:
            self.sup.draw(c, x + self.base.w, y + self.rise)
        if self.sub:
            self.sub.draw(c, x + self.base.w, y - self.drop)


class _Root:
    def __init__(self, body, style):
        self.body, self.style, self.sign = body, style, style.size * 0.55
        self.w, self.up, self.down = body.w + self.sign, body.up + style.size * 0.1, body.down

    def draw(self, c, x, y):
        c.setStrokeColor(self.style.color)
        c.setLineWidth(max(0.5, self.style.size * 0.05))
        top, low, s = y + self.up, y - self.down * 0.6, self.sign
        c.lines([(x + s * .1, y + self.up * .35, x + s * .35, y + self.up * .42),
                 (x + s * .35, y + self.up * .42, x + s * .6, low),
                 (x + s * .6, low, x + s, top), (x + s, top, x + self.w, top)])
        self.body.draw(c, x + s, y)


def _math(node, style):
    """An OMML element as a box."""
    def arg(parent, name, st=style):
        child = parent.find(_M + name)
        return _Row(_children(child, st) if child is not None else [])

    def _children(parent, st):
        return [box for child in parent for box in [_math(child, st)] if box is not None]

    if not isinstance(node.tag, str):
        return None
    tag = node.tag.replace(_M, "")
    small = style.but(size=style.size * 0.7)
    if tag == "r":
        text = "".join(t.text or "" for t in node.iter(_M + "t"))
        if not text:
            return None
        # As PowerPoint sets equations: serif, variables in italics, air
        # around the signs of an operation.
        serif = style.but(family="times new roman", bold=False, italic=text.isalpha() and len(text) == 1)
        return _Text(re.sub(r"\s*([=+\u2212\u00b1<>\u2264\u2265\u2260])\s*", " \\1 ", text) if len(text.strip()) == 1
                     and text.strip() in "=+\u2212\u00b1<>\u2264\u2265\u2260" else text, serif)
    if tag == "f":
        inner = style.but(size=style.size * 0.8)
        return _Fraction(arg(node, "num", inner), arg(node, "den", inner), style)
    if tag in ("sSup", "sSub", "sSubSup"):
        return _Scripts(arg(node, "e"), arg(node, "sup", small) if tag != "sSub" else None,
                        arg(node, "sub", small) if tag != "sSup" else None)
    if tag == "nary":
        char = node.find(f"{_M}naryPr/{_M}chr")
        sign = _Text(char.get(_M + "val") if char is not None else "\u222b", style.but(size=style.size * 1.3))
        return _Row([_Scripts(sign, arg(node, "sup", small), arg(node, "sub", small)), arg(node, "e")])
    if tag == "rad":
        return _Root(arg(node, "e"), style)
    if tag == "d":
        def fence(name, default):
            el = node.find(f"{_M}dPr/{_M}{name}")
            return el.get(_M + "val") if el is not None else default
        parts = [_Row(_children(e, style)) for e in node.findall(_M + "e")]
        inside = [p for i, e in enumerate(parts) for p in ([_Text(", ", style)] if i else []) + [e]]
        return _Row([_Text(t, style) if isinstance(t, str) else t
                     for t in [fence("begChr", "("), *inside, fence("endChr", ")")] if t])
    if tag.endswith("Pr"):
        return None
    return _Row(_children(node, style))


# --------------------------------------------------------------- colours

def _color(parent):
    """Colour of an element holding a:solidFill, or None when it has no fill."""
    fill = parent.find(qn("a:solidFill")) if parent is not None else None
    rgb = fill.find(qn("a:srgbClr")) if fill is not None else None
    if rgb is None:
        return None
    v = int(rgb.get("val"), 16)
    alpha = rgb.find(qn("a:alpha"))
    return Color((v >> 16) / 255, (v >> 8 & 255) / 255, (v & 255) / 255,
                 alpha=int(alpha.get("val")) / 100000 if alpha is not None else 1)


# ------------------------------------------------------- text in a shape

def _run_style(rpr, base):
    if rpr is None:
        return base
    kw = {}
    if rpr.get("sz"):
        kw["size"] = int(rpr.get("sz")) / 100
    if rpr.get("b") is not None:
        kw["bold"] = rpr.get("b") in ("1", "true")
    if rpr.get("i") is not None:
        kw["italic"] = rpr.get("i") in ("1", "true")
    latin = rpr.find(qn("a:latin"))
    if latin is not None and not latin.get("typeface", "+").startswith("+"):
        kw["family"] = latin.get("typeface").lower()
    color = _color(rpr)
    if color is not None:
        kw["color"] = color
    style = base.but(**kw)
    baseline = int(rpr.get("baseline") or 0) / 100000
    return style.but(size=style.size * 0.66, shift=style.size * baseline) if baseline else style


def _paragraph(p, width):
    """(lines, alignment, before, after, line spacing); a line is a _Row."""
    ppr = p.find(qn("a:pPr"))
    base = _run_style(ppr.find(qn("a:defRPr")) if ppr is not None else None, _Style())
    words, lines = [], []          # words: [box, is it a space]

    def flush():
        line, used = [], 0.0
        for box, space in words:
            if used + box.w > width + 0.05 and not space and any(not s for _, s in line):
                while line and line[-1][1]:
                    line.pop()
                lines.append(_Row([b for b, _ in line]))
                line, used = [], 0.0
            if space and not line and lines:
                continue
            line.append((box, space))
            used += box.w
        while line and line[-1][1]:
            line.pop()
        lines.append(_Row([b for b, _ in line]) if line else _Row([_Text("", base)]))
        words.clear()

    glue = False                   # the next piece continues the last word

    def add(box, space):
        nonlocal glue
        if glue and not space and words and not words[-1][1]:
            words[-1][0] = _Row([words[-1][0], box])
        else:
            words.append([box, space])
        glue = not space

    for el in p:
        if el.tag == qn("a:r"):
            style = _run_style(el.find(qn("a:rPr")), base)
            text = (el.findtext(qn("a:t")) or "").replace("\t", "    ")
            for i, row in enumerate(re.split(r"[\n\v]", text)):
                if i:
                    flush()
                for piece in re.findall(r" +|[^ ]+", row):
                    add(_Text(piece, style), piece[0] == " ")
        elif el.tag == qn("a:br"):
            flush()
            glue = False
        elif el.tag.endswith("}m"):
            box = _math(el, base)
            if box is not None:
                add(box, False)
    flush()

    def spacing(name):
        el = ppr.find(qn(f"a:{name}")) if ppr is not None else None
        pts = el.find(qn("a:spcPts")) if el is not None else None
        pct = el.find(qn("a:spcPct")) if el is not None else None
        return (int(pts.get("val")) / 100 if pts is not None else None,
                int(pct.get("val")) / 100000 if pct is not None else None)

    before, after = spacing("spcBef")[0] or 0, spacing("spcAft")[0] or 0
    align = ppr.get("algn", "l") if ppr is not None else "l"
    return lines, align, before, after, spacing("lnSpc")


def _draw_text(c, body, x, top, w, h):
    pr = body.find(qn("a:bodyPr"))
    left, upper, right, lower = (
        int(pr.get(k, d)) / EMU for k, d in (("lIns", 91440), ("tIns", 45720), ("rIns", 91440), ("bIns", 45720)))
    paragraphs = [_paragraph(p, w - left - right) for p in body.findall(qn("a:p"))]
    if not any(box.w for lines, *_ in paragraphs for box in lines):
        return
    rows, y = [], 0.0
    for i, (lines, align, before, after, (points, percent)) in enumerate(paragraphs):
        y += before if i else 0
        for line in lines:
            height = points or (line.up + line.down) * (percent or 1)
            rows.append((line, align, y + height - line.down * (1 if points else percent or 1)))
            y += height
        y += after if i < len(paragraphs) - 1 else 0
    free = h - upper - lower - y
    anchor = pr.get("anchor", "t")
    start = top - upper - (free / 2 if anchor == "ctr" else free if anchor == "b" else 0)
    for line, align, offset in rows:
        dx = {"ctr": 0.5, "r": 1.0}.get(align, 0.0) * (w - left - right - line.w)
        line.draw(c, x + left + dx, start - offset)


# ---------------------------------------------------------------- shapes

def _ring(points):
    return [("M", *points[0])] + [("L", *p) for p in points[1:]] + [("Z",)]


def _arc(cx, cy, rx, ry, a0, a1):
    """Bezier pieces of an ellipse arc, degrees, y downwards."""
    steps = max(1, math.ceil(abs(a1 - a0) / 90))
    d = math.radians((a1 - a0) / steps)
    k = 4 / 3 * math.tan(d / 4)
    out = []
    for i in range(steps):
        a = math.radians(a0) + d * i
        b = a + d
        out.append(("C", cx + rx * (math.cos(a) - k * math.sin(a)), cy + ry * (math.sin(a) + k * math.cos(a)),
                    cx + rx * (math.cos(b) + k * math.sin(b)), cy + ry * (math.sin(b) - k * math.cos(b)),
                    cx + rx * math.cos(b), cy + ry * math.sin(b)))
    return out


def _ellipse(cx, cy, rx, ry):
    return [("M", cx + rx, cy)] + _arc(cx, cy, rx, ry, 0, 360) + [("Z",)]


def _round_rect(w, h, r, r_low=None):
    low = r if r_low is None else r_low
    out = [("M", r, 0), ("L", w - r, 0)] + (_arc(w - r, r, r, r, -90, 0) if r else [])
    out += [("L", w, h - low)] + (_arc(w - low, h - low, low, low, 0, 90) if low else [])
    out += [("L", low, h)] + (_arc(low, h - low, low, low, 90, 180) if low else [])
    return out + [("L", 0, r)] + (_arc(r, r, r, r, 180, 270) if r else []) + [("Z",)]


def _star(w, h):
    pts = []
    for i in range(10):
        a, k = math.radians(-90 + 36 * i), 1 if i % 2 == 0 else 0.382
        pts.append((w / 2 + w / 2 * 1.05 * k * math.cos(a), h * 0.553 + h * 0.553 * k * math.sin(a)))
    return _ring(pts)


def _outline(kind, w, h, adj):
    """Path pieces inside a w x h box with y downwards."""
    m = min(w, h)

    def a(name, default):
        return adj.get(name, default) / 100000

    def pct(points):
        return _ring([(px * w, py * h) for px, py in points])

    if kind in ("ellipse", "smileyFace"):
        return _ellipse(w / 2, h / 2, w / 2, h / 2)
    if kind == "roundRect":
        return _round_rect(w, h, m * min(0.5, a("adj", 16667)))
    if kind == "round2SameRect":
        return _round_rect(w, h, m * min(0.5, a("adj1", 16667)), m * min(0.5, a("adj2", 0)))
    if kind == "snip2DiagRect":
        s, t = m * a("adj1", 0), m * a("adj2", 16667)
        return _ring([(s, 0), (w - t, 0), (w, t), (w, h - s), (w - s, h), (t, h), (0, h - t), (0, s)])
    if kind in ("chevron", "homePlate"):
        d = min(w, m * a("adj", 50000))
        pts = [(0, 0), (w - d, 0), (w, h / 2), (w - d, h), (0, h)]
        return _ring(pts + [(d, h / 2)] if kind == "chevron" else pts)
    if kind == "hexagon":
        d = min(w / 2, m * a("adj", 25000))
        return _ring([(0, h / 2), (d, 0), (w - d, 0), (w, h / 2), (w - d, h), (d, h)])
    if kind == "triangle":
        return _ring([(w * a("adj", 50000), 0), (w, h), (0, h)])
    if kind == "rtTriangle":
        return pct([(0, 0), (1, 1), (0, 1)])
    if kind == "diamond":
        return pct([(.5, 0), (1, .5), (.5, 1), (0, .5)])
    if kind == "star5":
        return _star(w, h)
    if kind == "rightArrow":
        d, s = min(w, m * a("adj2", 50000)), h * a("adj1", 50000) / 2
        return _ring([(0, h / 2 - s), (w - d, h / 2 - s), (w - d, 0), (w, h / 2),
                      (w - d, h), (w - d, h / 2 + s), (0, h / 2 + s)])
    if kind == "upArrow":
        d, s = min(h, m * a("adj2", 50000)), w * a("adj1", 50000) / 2
        return _ring([(w / 2 - s, h), (w / 2 - s, d), (0, d), (w / 2, 0), (w, d), (w / 2 + s, d), (w / 2 + s, h)])
    if kind == "heart":
        return [("M", w / 2, h / 4), ("C", w * .708, -h / 3, w * 1.5, h / 4, w / 2, h),
                ("C", -w * .5, h / 4, w * .292, -h / 3, w / 2, h / 4), ("Z",)]
    if kind == "lightningBolt":
        return pct([(.392, 0), (.594, .282), (.511, .312), (.766, .551), (.688, .581), (1, 1),
                    (.462, .690), (.568, .643), (.232, .451), (.345, .396), (0, .180)])
    if kind == "flowChartDocument":
        return [("M", 0, 0), ("L", w, 0), ("L", w, h * .802),
                ("C", w * .5, h * .802, w * .5, h * 1.108, 0, h * .934), ("Z",)]
    if kind == "cloud":
        blobs = [(.30, .33, .20, .27), (.53, .26, .18, .24), (.74, .32, .17, .24), (.84, .55, .16, .23),
                 (.66, .72, .19, .25), (.40, .75, .20, .24), (.17, .58, .17, .24), (.5, .5, .33, .33)]
        return [p for x, y, rx, ry in blobs for p in _ellipse(x * w, y * h, rx * w, ry * h)]
    if kind == "sun":
        out = _ellipse(w / 2, h / 2, w / 4, h / 4)
        for i in range(8):
            t = math.radians(45 * i)
            tips = [(t, 1.0), (t + .28, .66), (t - .28, .66)]
            out += _ring([(w / 2 + w / 2 * k * math.cos(b), h / 2 + h / 2 * k * math.sin(b)) for b, k in tips])
        return out
    return pct([(0, 0), (1, 0), (1, 1), (0, 1)])


def _freeform(geom, w, h):
    out = []
    for path in geom.iter(qn("a:path")):
        sx, sy = w / (int(path.get("w") or 0) or 1), h / (int(path.get("h") or 0) or 1)
        for cmd in path:
            pts = [v for pt in cmd.findall(qn("a:pt")) for v in (int(pt.get("x")) * sx, int(pt.get("y")) * sy)]
            kind = {"moveTo": "M", "lnTo": "L", "cubicBezTo": "C", "close": "Z"}.get(cmd.tag.split("}")[1])
            if kind:
                out.append((kind, *pts))
    return out


def _paint(c, pieces, fill, line, line_w, dash):
    path = c.beginPath()
    for kind, *v in pieces:
        if kind == "M":
            path.moveTo(v[0], -v[1])
        elif kind == "L":
            path.lineTo(v[0], -v[1])
        elif kind == "C":
            path.curveTo(v[0], -v[1], v[2], -v[3], v[4], -v[5])
        else:
            path.close()
    if fill is not None:
        c.setFillColor(fill)
    if line is not None:
        c.setStrokeColor(line)
        c.setLineWidth(line_w)
        if dash:
            c.setDash([line_w * d for d in dash])
    if fill is not None or line is not None:
        c.drawPath(path, fill=int(fill is not None), stroke=int(line is not None), fillMode=1)


def _box(xfrm):
    off, ext = xfrm.find(qn("a:off")), xfrm.find(qn("a:ext"))
    return [int(v) / EMU for v in (off.get("x"), off.get("y"), ext.get("cx"), ext.get("cy"))]


def _draw_sp(c, sp, page_h):
    pr = sp.find(qn("p:spPr"))
    xfrm = pr.find(qn("a:xfrm"))
    if xfrm is None:
        return
    x, y, w, h = _box(xfrm)
    ln = pr.find(qn("a:ln"))
    line = _color(ln)
    dash = ln.find(qn("a:prstDash")) if ln is not None else None
    dash = {"dash": (4, 3), "sysDash": (3, 1), "sysDot": (1, 1), "dot": (1, 3), "lgDash": (8, 3)}.get(
        dash.get("val")) if dash is not None else None
    c.saveState()
    c.translate(x + w / 2, page_h - y - h / 2)
    if xfrm.get("rot"):
        c.rotate(-int(xfrm.get("rot")) / 60000)
    c.saveState()
    c.scale(-1 if xfrm.get("flipH") == "1" else 1, -1 if xfrm.get("flipV") == "1" else 1)
    c.translate(-w / 2, h / 2)
    preset, custom = pr.find(qn("a:prstGeom")), pr.find(qn("a:custGeom"))
    fill, line_w = _color(pr), int(ln.get("w") or 9525) / EMU if ln is not None else 0.75
    if fill is not None or line is not None:
        if custom is not None:
            pieces, kind = _freeform(custom, w, h), "custom"
        else:
            kind = preset.get("prst") if preset is not None else "rect"
            adj = {g.get("name"): int(g.get("fmla").split()[1]) for g in preset.iter(qn("a:gd"))
                   if g.get("fmla", "").startswith("val ")} if preset is not None else {}
            pieces = _outline(kind, w, h, adj)
        _paint(c, pieces, fill, line, line_w, dash)
        if kind in ("smileyFace", "actionButtonHelp") and fill is not None:
            ink = Color(fill.red * .6, fill.green * .6, fill.blue * .6)
            if kind == "smileyFace":
                _paint(c, _ellipse(w / 2, h / 2, w / 2, h / 2), fill, line or ink, line_w, None)
                for ex in (.35, .65):
                    _paint(c, _ellipse(ex * w, .37 * h, w * .05, h * .05), ink, None, 0, None)
                mouth = _arc(w / 2, h * .5, w * .29, h * .29, 25, 155)
                a = math.radians(25)
                _paint(c, [("M", w / 2 + w * .29 * math.cos(a), h * .5 + h * .29 * math.sin(a))] + mouth,
                       None, ink, max(0.75, w * .04), None)
            else:
                mark = _Text("?", _Style("arial", h * .7, True, color=ink))
                mark.draw(c, (w - mark.w) / 2, -h * .75)
    c.restoreState()
    body = sp.find(qn("p:txBody"))
    if body is not None:
        _draw_text(c, body, -w / 2, h / 2, w, h)
    c.restoreState()


def _draw_pic(c, pic, part, page_h):
    x, y, w, h = _box(pic.find(qn("p:spPr")).find(qn("a:xfrm")))
    blip = pic.find(qn("p:blipFill"))
    image = ImageReader(io.BytesIO(part.related_part(blip.find(qn("a:blip")).get(_R + "embed")).blob))
    crop = blip.find(qn("a:srcRect"))
    l, t, r, b = ((int(crop.get(k) or 0) / 100000 for k in "ltrb") if crop is not None else (0, 0, 0, 0))
    full_w, full_h = w / (1 - l - r), h / (1 - t - b)
    c.saveState()
    clip = c.beginPath()
    clip.rect(x, page_h - y - h, w, h)
    c.clipPath(clip, stroke=0)
    c.drawImage(image, x - l * full_w, page_h - y - h - b * full_h, full_w, full_h, mask="auto")
    c.restoreState()


# ---------------------------------------------------------------- charts

def _chart_color(fmt, default):
    try:
        v = str(fmt.fill.fore_color.rgb)
        return Color(*(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    except Exception:
        return default


def _number(v, decimals):
    return f"{v:.{decimals}f}"


def _draw_chart(c, chart, x, y, w, h, page_h):
    plot = chart.plots[0]
    names = [str(n) for n in plot.categories]
    series = [(s.name, [float(v or 0) for v in s.values], s) for s in plot.series]
    decimals = next((d for d in (0, 1) if all(abs(v - round(v, d)) < 1e-9 for _, vs, _ in series for v in vs)), 2)
    try:
        v = str(plot.data_labels.font.color.rgb)
        ink = Color(*(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    except Exception:
        ink = Color(0, 0, 0)
    grey, black = Color(.45, .45, .45), Color(0, 0, 0)
    label, small = _Style("arial", 9, color=ink), _Style("arial", 10, color=black)
    kind = type(plot).__name__
    colors = [_chart_color(s.format, grey) for _, _, s in series]
    c.saveState()
    c.translate(x, page_h - y - h)

    def text(value, style, cx, by, room=None):
        t = _Text(value, style)
        while room and t.w > room and len(value) > 2:
            value = value.rstrip("\u2026")[:-1] + "\u2026"
            t = _Text(value, style)
        t.draw(c, cx - t.w / 2, by)

    if kind == "PiePlot":
        values = series[0][1]
        colors = [_chart_color(series[0][2].points[i].format, grey) for i in range(len(values))]
        total, r = sum(values) or 1, min(w, h - 34) / 2 - 6
        cx, cy, start = w / 2, 28 + (h - 28) / 2, 90.0
        for v, color in zip(values, colors):
            sweep = 360 * v / total
            c.setFillColor(color)
            c.setStrokeColor(Color(1, 1, 1))
            c.setLineWidth(0.75)
            if sweep > 359.9:
                c.circle(cx, cy, r, fill=1)
            elif sweep:
                c.wedge(cx - r, cy - r, cx + r, cy + r, start - sweep, sweep, fill=1)
            mid = math.radians(start - sweep / 2)
            text(_number(v, decimals), label, cx + r * .72 * math.cos(mid), cy + r * .72 * math.sin(mid) - 3)
            start -= sweep
        legend = list(zip(names, colors))
    else:
        legend = list(zip([n for n, _, _ in series], colors)) if len(series) > 1 else []
        bottom, left, right = 26 + (18 if legend else 0), 12.0, w - 12.0
        every = [v for _, vs, _ in series for v in vs]
        high, low = max(every + [0]), min(every + [0])
        high = high * 1.15 if high > 0 else 0
        scale = (h - bottom - 10) / ((high - low) or 1)
        zero, slot = bottom - low * scale, (right - left) / max(1, len(names))
        for i, name in enumerate(names):
            text(name, small, left + slot * (i + .5), bottom - 14, slot - 4)
        if kind == "LinePlot":
            for (_, vs, _), color in zip(series, colors):
                pts = [(left + slot * (i + .5), zero + v * scale) for i, v in enumerate(vs)]
                c.setStrokeColor(color)
                c.setFillColor(color)
                c.setLineWidth(2.25)
                c.lines([(*p, *q) for p, q in zip(pts, pts[1:])])
                for px, py in pts:
                    c.setFillColor(color)
                    c.circle(px, py, 3, stroke=0, fill=1)
                for (px, py), v in zip(pts, vs):
                    text(_number(v, decimals), label, px, py + 6)
        else:
            gap = (getattr(plot, "gap_width", None) or 150) / 100
            bar = slot / (len(series) + gap)
            for k, ((_, vs, _), color) in enumerate(zip(series, colors)):
                for i, v in enumerate(vs):
                    bx, bh = left + slot * i + bar * (gap / 2 + k), v * scale
                    c.setFillColor(color)
                    c.rect(bx, min(zero, zero + bh), bar, abs(bh), stroke=0, fill=1)
                    text(_number(v, decimals), label, bx + bar / 2, zero + bh + 4 if v >= 0 else zero + bh - 11)
        c.setStrokeColor(grey)
        c.setLineWidth(0.75)
        c.line(left, zero, right, zero)
    if legend:
        items = [(_Text(n, small), color) for n, color in legend]
        lx = max(0, (w - sum(t.w + 22 for t, _ in items)) / 2)
        for t, color in items:
            c.setFillColor(color)
            c.rect(lx, 8, 7, 7, stroke=0, fill=1)
            t.draw(c, lx + 11, 8)
            lx += t.w + 22
    c.restoreState()


# ---------------------------------------------------------------- slides

def to_pdf(pptx_bytes: bytes) -> io.BytesIO:
    prs = Presentation(io.BytesIO(pptx_bytes))
    page_w, page_h = prs.slide_width / EMU, prs.slide_height / EMU
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=(page_w, page_h))
    for slide in prs.slides:
        background = _color(slide._element.find(f".//{qn('p:bgPr')}"))
        c.setFillColor(background or Color(1, 1, 1))
        c.rect(0, 0, page_w, page_h, stroke=0, fill=1)
        charts = {s.shape_id: s.chart for s in slide.shapes if getattr(s, "has_chart", False)}
        for el in slide.shapes._spTree:
            if el.tag == _MC + "AlternateContent":  # an equation: take the real one
                el = el.find(f"{_MC}Choice/{qn('p:sp')}")
            if el is None or not isinstance(el.tag, str):
                continue
            if el.tag == qn("p:sp"):
                _draw_sp(c, el, page_h)
            elif el.tag == qn("p:pic"):
                _draw_pic(c, el, slide.part, page_h)
            elif el.tag == qn("p:graphicFrame"):
                chart = charts.get(int(el.find(f".//{qn('p:cNvPr')}").get("id")))
                if chart is not None:
                    _draw_chart(c, chart, *_box(el.find(qn("p:xfrm"))), page_h)
        c.showPage()
    c.save()
    out.seek(0)
    return out
