"""Presentation slides: dark, quiet, large type, one accent colour.

The composition comes from the model (deck_canvas); this module sets the text
blocks, and keeps a plain arrangement of its own for a slide or a deck that
the model did not compose.

Nothing on a slide is decoration: no pictures of our own, no badges, no
rounded cards. What makes one deck differ from another is the tint of the
background and its accent (topic_design.PALETTES), the page composition
(LOOKS), the typefaces (FACES), and the way each block is set out, which
also takes turns inside one deck. The model writes nothing for this: it only
names the palette, the rest is picked when the deck is made and kept with it.

Every block is measured before anything is drawn. draw() returns None when
the text does not fit, and the slide goes to the ordinary renderer.
"""

from __future__ import annotations

import io
import os
import re
import zlib
from dataclasses import dataclass, replace

from pptx.enum.shapes import MSO_SHAPE as S
from pptx.util import Inches

from app import deck_design as dd

LOOKS = ("top", "rule", "side", "split", "number", "band")
# title face, text face; all of them have the Tajik letters
FACES = (("Segoe UI", "Segoe UI"), ("Cambria", "Segoe UI"), ("Calibri", "Calibri"), ("Cambria", "Calibri"))
W, H = dd.SLIDE_W_IN, dd.SLIDE_H_IN
LEFT, CENTER, RIGHT = dd.PP_ALIGN.LEFT, dd.PP_ALIGN.CENTER, dd.PP_ALIGN.RIGHT


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float


# --- colours ------------------------------------------------------------

def mix(a: str, b: str, t: float) -> str:
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in zip(dd._tuple(a), dd._tuple(b)))


def toned(d: dd.Design, bg: str) -> dd.Design:
    """The same palette for a slide or a panel with another background."""
    return replace(d, bg=bg, accent_soft=mix(bg, d.ink, .08), hairline=mix(bg, d.ink, .26), muted=mix(d.ink, bg, .26))


# --- text ---------------------------------------------------------------

def _plain(value) -> str:
    from app.export_builder import _math_plain
    return re.sub(r"\s+", " ", _math_plain(str(value if value is not None else ""))).strip()


# Average width of a letter against the point size (Cyrillic, bold is wider).
_NARROW = .53
_LEADING = 1.33


def lines(s: str, w: float, pt: float) -> int:
    """How many lines s takes, wrapped word by word."""
    room, n, used = w * 72 / (pt * _NARROW), 1, 0.0
    for word in s.split():
        size = sum(1.28 if ch.isupper() or ch in "мшщжюыфМ" else .55 if ch in ".,:;!|()il' " else 1 for ch in word)
        if used and used + .55 + size > room:
            n, used = n + 1, size
        else:
            used += size + (.55 if used else 0)
        while used > room:
            n, used = n + 1, used - room
    return n


def fit(s: str, w: float, h: float, sizes, leading: float = _LEADING, bold: bool = False):
    """(size, height) of the largest size at which s fits w x h, or None."""
    if not s:
        return sizes[0], 0.0
    # A narrow column wraps less evenly than the average letter promises.
    room = (w - .2) * (.88 if bold else .95) * (.93 if w < 5 else 1)
    for pt in sizes:
        if max(len(p) for p in s.split()) * pt * .62 / 72 > room:
            continue
        need = lines(s, room, pt) * pt * leading / 72 + .1
        if need <= h:
            return pt, need
    return None


def text(slide, x, y, w, h, s, pt, color, d, title=False, align=LEFT, bold=None):
    # A serif title is large and regular; a sans one is bold.
    heavy = title and d.title_font != "Cambria" if bold is None else bold
    dd._text(slide, x, y, w, h, s, pt, color, d.title_font if title else d.body_font, bold=heavy, align=align)


def rect(slide, x, y, w, h, fill):
    return dd._shape(slide, S.RECTANGLE, x, y, w, h, fill, None, 1)


def rule(slide, x, y, w, color, thick=.015):
    rect(slide, x, y, w, thick, color)


def dd_bg(slide, color):
    from app.export_builder import _set_slide_bg
    _set_slide_bg(slide, *dd._tuple(color))


class Deck:
    """What stays the same through one deck."""

    def __init__(self, d: dd.Design, content: dict, look: str, face: int = 0, plan: dict | None = None):
        head, body = (plan["head"], plan["body"]) if plan else FACES[face % len(FACES)]
        self.plan = plan   # what the model composed, see deck_canvas
        self.d = replace(d, title_font=head, body_font=body, label_font=body)
        self.content, self.look = content, look
        self.name = _plain(content.get("title"))
        # The second background: for panels and for the slides that stand out.
        # Less of a very light accent, so that text stays readable on it.
        from app.deck_canvas import contrast
        share = .2
        while share > .04 and contrast(toned(d, mix(d.bg, d.accent, share)).muted, mix(d.bg, d.accent, share)) < 4.6:
            share -= .03
        self.deep = mix(d.bg, d.accent, share)
        self.seed = zlib.crc32(str(content.get("title") or "").encode())


# --- blocks: each returns a function that draws it, or None if no room ---

_SIZES = (34, 32, 30, 28, 26, 24, 22, 20, 18, 17, 16)
_SPLIT = re.compile(r"\s+[—–-]\s+|:\s+")


def _pair(s: str) -> tuple[str, str]:
    parts = _SPLIT.split(s, maxsplit=1)
    if len(parts) == 2 and 1 <= len(parts[0]) <= 30 and len(parts[1]) > 2:
        return parts[0], parts[1]
    return "", s


def _grid(items, box: Box, cols: int, k: Deck, d, look: str):
    """Columns. look: rule (a line above each), number (a numeral above) or panel (a flat fill)."""
    n, gap = len(items), .4 if look != "panel" else .2
    rows = -(-n // cols)
    w = (box.w - gap * (cols - 1)) / cols
    room = (box.h - .3 * (rows - 1)) / rows
    pad, top = (.3, .3) if look == "panel" else (0, .85 if look == "number" else .25)
    inner = w - 2 * pad + (.1 if pad else 0)
    for pt in _SIZES:
        small = max(16, pt - 4)
        need = []
        for head, body in items:
            a = fit(head, inner, 9, (pt,), bold=True) if head else (pt, 0.0)
            b = fit(body, inner, 9, (small if head else pt,)) if body else (pt, 0.0)
            if a is None or b is None:
                break
            need.append((a[1], b[1]))
        if len(need) == n and max(a + b for a, b in need) + top + pad <= room:
            break
    else:
        return None
    tall = max(a + b for a, b in need) + top + pad
    h = min(room, max(tall, min(room, 3.2 if rows == 1 else 1.9)) if look == "panel" else tall + (.35 if rows > 1 else 0))

    def draw(slide):
        for j, ((head, body), (ha, hb)) in enumerate(zip(items, need)):
            x, y = box.x + j % cols * (w + gap), box.y + j // cols * (h + (.2 if look == "panel" else .3))
            if look == "panel":
                rect(slide, x, y, w, h, d.accent_soft)
            else:
                rule(slide, x, y, w, d.accent if look == "rule" else d.hairline, .03 if look == "rule" else .015)
                if look == "number":
                    text(slide, x - .1, y + .12, w, .7, str(j + 1), 32, d.accent, d, True)
            at, tx = y + top, x + pad - .1
            if head:
                text(slide, tx, at, inner + .1, ha, head, pt, d.accent if look == "panel" else d.ink, d, True)
            if body:
                text(slide, tx, at + ha, inner + .1, hb, body, small if head else pt, d.muted if head else d.ink, d)
    draw.pt = pt
    return draw


def _defs(items, box: Box, k: Deck, d):
    """Term on the left, its meaning on the right, a thin line between the rows."""
    n = len(items)
    side = min(4.2, box.w * .34)
    for pt in _SIZES:
        hs = [(fit(a, side - .3, 9, (pt,), bold=True), fit(b, box.w - side, 9, (max(16, pt - 2),))) for a, b in items]
        if all(a and b for a, b in hs) and max(max(a[1], b[1]) for a, b in hs) + .3 <= box.h / n:
            break
    else:
        return None
    h = min(box.h / n, max(1.05, max(max(a[1], b[1]) for a, b in hs) + .45))

    def draw(slide):
        for j, ((a, b), (ha, hb)) in enumerate(zip(items, hs)):
            y = box.y + j * h
            if j:
                rule(slide, box.x, y, box.w, d.hairline)
            text(slide, box.x - .1, y + (h - ha[1]) / 2, side - .2, ha[1], a, pt, d.accent, d, True)
            text(slide, box.x + side - .1, y + (h - hb[1]) / 2, box.w - side + .1, hb[1], b, max(16, pt - 2), d.ink, d)
    draw.pt = pt
    return draw


def _lines(items, box: Box, k: Deck, d, ruled=True):
    """Large numerals and the text beside them."""
    n = len(items)
    room = box.h / n
    whole = [f"{a} — {b}" if a else b for a, b in items]
    for pt in _SIZES:
        hs = [fit(s, box.w - .95, 9, (pt,)) for s in whole]
        if None not in hs and max(x[1] for x in hs) + .2 <= room:
            break
    else:
        return None
    h = min(room, max(1.15, max(x[1] for x in hs) + .5))
    big = min(36, pt + 8)

    def draw(slide):
        for j, (s, x) in enumerate(zip(whole, hs)):
            y = box.y + j * h
            if ruled and j:
                rule(slide, box.x, y, box.w, d.hairline)
            nh = big * _LEADING / 72 + .1
            # the numeral stands on the first line of the text
            first = pt * _LEADING / 72 + .1
            ty = y + (h - x[1]) / 2
            text(slide, box.x - .1, ty + (first - nh) / 2, .95, nh, str(j + 1), big, d.accent, d, True)
            text(slide, box.x + .85, ty, box.w - .85, x[1], s, pt, d.ink, d)
    draw.pt = pt
    return draw


def _best(options, turn: int, good: int = 20):
    """The next option in turn whose text stays large; failing that, the one with the largest text."""
    found = []
    for j in range(len(options)):
        done = options[(turn + j) % len(options)]()
        if done:
            if done.pt >= good:
                return done
            found.append(done)
    return max(found, key=lambda x: x.pt) if found else None


def listing(points: list[str], box: Box, k: Deck, d, turn: int):
    items = [_pair(p) for p in points]
    paired = sum(1 for a, _ in items if a) == len(items)
    if not paired:
        items = [("", p) for p in points]
    n, wide = len(items), box.w > 9
    cols = 1 if n == 1 else n if n <= 4 and box.w / n >= 2.3 else 3 if wide else 2
    flat = n > 1 and (wide or n % cols == 0)
    options = [
        (lambda: _defs(items, box, k, d)) if paired else lambda: _lines(items, box, k, d),
        lambda: _grid(items, box, cols, k, d, "rule") if flat else None,
        lambda: _lines(items, box, k, d, ruled=False),
        lambda: _grid(items, box, 2 if n == 4 else cols, k, d, "panel") if flat and n != 5 else None,
        lambda: _grid(items, box, cols, k, d, "number") if flat else None,
    ]
    if wide and n > 2 and not paired and max(map(len, points)) <= 24:
        # a few words each: rows fill the slide, columns would leave half of it empty
        options = [options[0], options[2]]
    return _best(options, turn)


def _timeline(steps, box: Box, k: Deck, d):
    """Steps under one another along a vertical line."""
    n = len(steps)
    room = box.h / n
    side = box.w * .36
    for tpt, bpt in ((30, 24), (28, 22), (26, 21), (24, 20), (22, 19), (20, 18), (18, 17), (17, 16), (16, 15)):
        hs = [(fit(a, side - .9, 9, (tpt,), bold=True), fit(b, box.w - side - .1, 9, (bpt,)) if b else (bpt, 0.0)) for a, b in steps]
        if all(x and y for x, y in hs) and max(max(x[1], y[1]) for x, y in hs) + .12 <= room:
            break
    else:
        return None
    h = min(room, 1.25)

    def draw(slide):
        rect(slide, box.x + .04, box.y + h / 2, .02, h * (n - 1), d.hairline)
        for j, ((a, b), (ha, hb)) in enumerate(zip(steps, hs)):
            y = box.y + j * h
            rect(slide, box.x - .02, y + h / 2 - .07, .14, .14, d.accent)
            text(slide, box.x + .4, y + (h - ha[1]) / 2, side - .5, ha[1], a, tpt, d.ink, d, True)
            if b:
                text(slide, box.x + side, y + (h - hb[1]) / 2, box.w - side, hb[1], b, bpt, d.muted, d)
    draw.pt = tpt
    return draw


def _path(steps, box: Box, k: Deck, d):
    """One line across the slide with a mark for each step, the text below it."""
    n = len(steps)
    if n < 2 or n > 5 or (box.w < 9 and n > 3):
        return None
    slot = box.w / n
    w = slot - .3
    for tpt, bpt in ((30, 24), (28, 22), (26, 20), (24, 19), (22, 18), (20, 17), (18, 16), (17, 15)):
        hs = [(fit(a, w, 9, (tpt,), bold=True), fit(b, w, 9, (bpt,)) if b else (bpt, 0.0)) for a, b in steps]
        if all(x and y for x, y in hs) and max(x[1] for x, _ in hs) + max(y[1] for _, y in hs) + .55 <= box.h:
            break
    else:
        return None
    head = max(x[1] for x, _ in hs)

    def draw(slide):
        y = box.y + min(.5, (box.h - head - max(b[1] for _, b in hs) - .5) * .3)
        rule(slide, box.x, y + .06, box.w, d.hairline, .02)
        for j, ((a, b), (ha, hb)) in enumerate(zip(steps, hs)):
            x = box.x + slot * j
            rect(slide, x, y, .14, .14, d.accent)
            text(slide, x - .1, y + .35, w + .1, ha[1], a, tpt, d.ink, d, True)
            if b:
                text(slide, x - .1, y + .4 + head, w + .1, hb[1], b, bpt, d.muted, d)
    draw.pt = tpt
    return draw


def process(steps: list[tuple[str, str]], box: Box, k: Deck, d, turn: int):
    n = len(steps)
    cols = n if n <= 4 and box.w > 9 else 3 if box.w > 9 else 2
    options = [
        lambda: _grid(steps, box, cols, k, d, "number") if n <= 6 else None,
        lambda: _path(steps, box, k, d),
        lambda: _timeline(steps, box, k, d),
        lambda: _grid(steps, box, cols, k, d, "rule") if n <= 4 else None,
    ]
    return _best(options, turn, 18) or _grid(steps, box, 2 if box.w < 9 else 3, k, d, "number")


def table(rows: list[list[str]], box: Box, k: Deck, d, turn: int):
    n = len(rows[0])
    if n > 5 or len(rows) > 8 or n < 2:
        return None
    rows = [(r + [""] * n)[:n] for r in rows]
    need = [min(44, max(9, *(len(r[c]) for r in rows))) for c in range(n)]
    ws = [box.w * x / sum(need) for x in need]
    look = ("ruled", "head", "bands")[turn % 3]
    pad = 0 if look == "ruled" else .2
    for pt in (26, 24, 22, 20, 18, 17, 16, 15, 14):
        hs = []
        for r in rows:
            cells = [fit(c, w - .2 - pad, 9, (pt,), bold=True) for c, w in zip(r, ws)]
            if None in cells:
                break
            hs.append(max(c[1] for c in cells) + .24)
        if len(hs) == len(rows) and sum(hs) <= box.h:
            break
    else:
        return None
    spare = min(.38, (box.h - sum(hs)) / len(rows))
    hs = [h + spare for h in hs]

    def draw(slide):
        y = box.y
        for i, (r, h) in enumerate(zip(rows, hs)):
            head = i == 0
            if look == "head" and head:
                rect(slide, box.x, y, box.w, h, d.accent)
            if look == "bands" and not head and i % 2:
                rect(slide, box.x, y, box.w, h, d.accent_soft)
            x = box.x
            for c, (cell, w) in enumerate(zip(r, ws)):
                if cell:
                    th = fit(cell, w - .2 - pad, 9, (pt,), bold=True)[1]
                    color = (d.on_accent if look == "head" else d.accent) if head else d.muted if c == 0 and n > 2 else d.ink
                    text(slide, x + pad - .1, y + (h - th) / 2, w - .1 - pad, th, cell, pt, color, d, bold=head)
                x += w
            y += h
            if look != "bands" and i < len(rows) - 1 or head and look == "bands":
                rule(slide, box.x, y - .01, box.w, d.accent if head else d.hairline, .025 if head else .015)
    return draw


def duel(names, criteria, values, box: Box, k: Deck, d):
    """Two things compared: two flat panels side by side."""
    if box.w < 9 or len(criteria) > 4:
        return None
    gap = .2
    w = (box.w - gap) / 2
    for pt in (28, 26, 24, 22, 20, 18, 17, 16, 15):
        rows = [[(fit(c, w - .6, 9, (15,)), fit(v, w - .6, 9, (pt,))) for c, v in zip(criteria, vs)] for vs in values]
        if all(a and b for r in rows for a, b in r):
            step = [max(r[j][0][1] + r[j][1][1] for r in rows) + .16 for j in range(len(criteria))]
            if sum(step) + 1.25 <= box.h:
                break
    else:
        return None
    heads = [fit(x, w - .6, .75, (28, 26, 24, 22, 20, 18, 16), bold=True) for x in names]
    if None in heads:
        return None
    h = min(box.h, sum(step) + 1.45)

    def draw(slide):
        for j, name in enumerate(names):
            x = box.x + j * (w + gap)
            rect(slide, x, box.y, w, h, d.accent_soft)
            text(slide, x + .25, box.y + .22, w - .5, heads[j][1], name, heads[j][0], d.accent, d, True)
            rule(slide, x + .35, box.y + 1.02, w - .7, d.hairline)
            y = box.y + 1.15
            for c, v, (a, b), s in zip(criteria, values[j], rows[j], step):
                text(slide, x + .25, y, w - .5, a[1], c, 15, d.muted, d)
                text(slide, x + .25, y + a[1] - .06, w - .5, b[1], v, pt, d.ink, d)
                y += s
    return draw


def _line_art(path: str, color: str):
    """A black-and-white diagram redrawn in the slide's text colour, or None
    for a coloured picture, which stays as it is."""
    from PIL import Image, ImageChops
    with Image.open(path) as im:
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            page = Image.new("RGBA", im.size, "#FFFFFF")
            im = Image.alpha_composite(page, im)
        im = im.convert("RGB")
    small = im.resize((160, 160))
    red, green, blue = small.split()
    spread = ImageChops.lighter(ImageChops.difference(red, green), ImageChops.difference(green, blue))
    coloured = sum(spread.histogram()[26:]) / 25600
    corners = [im.getpixel(p) for p in ((2, 2), (im.width - 3, 2), (2, im.height - 3), (im.width - 3, im.height - 3))]
    if coloured > .01 or min(min(c) for c in corners) < 235:
        return None
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return io.BytesIO(_light(buf.getvalue(), color))


def _light(png: bytes, color: str) -> bytes:
    """A formula drawn black on white, turned into the slide's own text colour."""
    from PIL import Image, ImageOps
    alpha = ImageOps.invert(Image.open(io.BytesIO(png)).convert("L"))
    out = Image.new("RGBA", alpha.size, (*dd._tuple(color), 0))
    out.putalpha(alpha)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def _formula(points, box: Box, k: Deck, d):
    from app.math_render import measure, render_png
    main = next((p for p in points if "$" in p), None)
    if not main or box.h < 1.8:
        return None
    src = main.strip().strip("$").strip()
    if "$" in src or re.search(r"[а-яёӣӯҳҷқғ]{3,}", re.sub(r"\\text\{[^}]*\}", "", src), re.I):
        return None
    rest = [_plain(p) for p in points if p != main][:3]
    def size_in(w, h):
        for size in (72, 64, 56, 48, 42, 36, 32, 28, 24, 20):
            a = measure(src, size)
            if a[0] / 72 <= w - .7 and (a[1] + a[2]) / 72 + .3 <= h:
                return size, a[0] / 72, (a[1] + a[2]) / 72
        return None

    # beside the notes, or above them when the formula is long
    side = Box(box.x, box.y, box.w * .48, min(box.h, 3.4))
    notes = Box(box.x + box.w * .52, box.y, box.w * .48, min(box.h, 3.4))
    best = size_in(side.w, side.h) if rest else None
    block = _lines([("", p) for p in rest], notes, k, d) if best and best[0] >= 32 else None
    if block is None:
        low = [fit(p, box.w - 1, .8, (22, 20, 18, 16)) for p in rest]
        if None in low:
            return None
        below = sum(x[1] for x in low) + .1 * len(low)
        side = Box(box.x, box.y, box.w, min(2.8, box.h - below - .25))
        best = size_in(side.w, side.h)
        if best is None:
            return None
    size, w, h = best
    png = render_png(src, size, pad=4, oversample=3)
    if not png:
        return None

    def draw(slide):
        x = side.x + (side.w - w) / 2
        if block:
            rect(slide, side.x, side.y, side.w, side.h, d.accent_soft)
        slide.shapes.add_picture(io.BytesIO(_light(png, d.ink)), Inches(x), Inches(side.y + (side.h - h) / 2), Inches(w), Inches(h))
        if block:
            block(slide)
            return
        y = side.y + side.h + .25
        for s, (pt, th) in zip(rest, low):
            text(slide, box.x + .5, y, box.w - 1, th, s, pt, d.ink, d, align=CENTER)
            y += th + .1
    return draw


def _code(code: dict, box: Box, k: Deck, d):
    src = str(code.get("snippet") or "").strip("\n").expandtabs(4).split("\n")
    say = _plain(code.get("explanation"))
    foot = fit(say, box.w, 1.2, (20, 18, 17, 16)) if say else (18, 0.0)
    if foot is None or not any(src):
        return None
    for pt in (24, 22, 20, 18, 16, 15, 14):
        h = len(src) * pt * 1.25 / 72 + .5
        if max(map(len, src)) * pt * .56 / 72 <= box.w - 1.4 and h + foot[1] + .2 <= box.h:
            break
    else:
        return None

    def draw(slide):
        rect(slide, box.x, box.y, box.w, h, d.accent_soft)
        for j, row in enumerate(src):
            y = box.y + .22 + j * pt * 1.25 / 72
            dd._text(slide, box.x + .1, y, .6, .4, str(j + 1), max(12, pt - 4), d.muted, "Consolas", align=RIGHT)
            if row.strip():
                dd._text(slide, box.x + .85, y, box.w - 1, .4, row.replace(" ", "\u00a0"), pt, d.ink, "Consolas")
        if say:
            text(slide, box.x - .1, box.y + h + .2, box.w + .1, foot[1], say, foot[0], d.muted, d)
    return draw


# --- the page around a block ------------------------------------------------

def _title(slide, x, y, w, h, s, d, color=None, sizes=(38, 35, 32, 29, 26, 23, 20, 18), low=False):
    pt, th = fit(s, w, h, sizes, bold=True) or (sizes[-1], h)
    text(slide, x - .1, y + (max(0, h - th) if low else 0), w + .1, th, s, pt, color or d.ink, d, True)


def _box(look: str, wide: bool) -> Box:
    if look == "side" and not wide:
        return Box(4.75, .95, 7.7, 5.7)
    if look == "number" and not wide:
        return Box(2.4, 1.8, 10.05, 4.85)
    if look == "split":
        return Box(.9, 2.25, 11.55, 4.4)
    return Box(.9, 1.95, 11.55, 4.7)


def _foot(slide, k: Deck, d, i, x=.9, name=True):
    if name:
        s = k.name if len(k.name) <= 60 else k.name[:59].rstrip() + "…"
        text(slide, x - .1, 6.92, 9, .32, s, 12, mix(d.muted, d.bg, .1), d)
    text(slide, 11.4, 6.92, 1.15, .32, str(i + 1), 12, d.muted, d, align=RIGHT)


def _frame(slide, k: Deck, d, i, title, wide, beside="") -> None:
    look = k.look
    dd_bg(slide, d.bg)
    if look == "side" and not wide:
        rect(slide, 0, 0, 4.1, H, k.deep)
        e = toned(d, k.deep)
        _title(slide, .6, .9, 3.1, 3.6, title, e, sizes=(34, 31, 28, 25, 22, 19, 17))
        text(slide, .5, 6.92, 2, .32, str(i + 1), 12, e.muted, e)
        return
    if look == "band":
        rect(slide, 0, 0, W, 1.5, k.deep)
        _title(slide, .9, .3, 11.5, .95, title, d)
    elif look == "number" and not wide:
        text(slide, .8, .38, 1.5, 1.2, str(i + 1), 60, d.accent, d, True)
        _title(slide, 2.4, .55, 10.05, 1.0, title, d)
        rect(slide, 2.0, .6, .015, 6.0, d.hairline)
        _foot(slide, k, d, i, 2.4)
        return
    elif look == "split":
        _title(slide, .9, .6, 5.3 if beside else 11.5, 1.4, title, d, sizes=(36, 33, 30, 27, 24, 21, 18))
        if beside:
            pt, th = fit(beside, 5.4, 1.45, (20, 19, 18, 17, 16))
            text(slide, 6.95, .66, 5.5, th, beside, pt, d.muted, d)
    else:
        _title(slide, .9, .6, 11.5, .95, title, d)
        if look == "rule":
            rule(slide, .9, 1.62, 11.55, d.hairline)
    _foot(slide, k, d, i)


# --- slides that stand out ----------------------------------------------------

def _opening(slide, k: Deck, d, i, title, points, lead):
    """First slide: what the lesson is about, and its questions on the other half."""
    if not points:
        return None
    flip = k.seed % 2 == 1
    e = toned(d, k.deep)
    x = 7.5 if flip else .9
    t = fit(title, 5.1, 2.6, (46, 42, 38, 34, 30, 26, 23), bold=True)
    if t is None:
        return None
    s = fit(lead, 5.1, 5.5 - t[1], (22, 21, 20, 18, 17)) if lead else (20, 0.0)
    block = _lines([("", p) for p in points], Box(.9 if flip else 7.5, .95, 4.95, 5.6), k, e)
    if s is None or block is None:
        return None

    def draw():
        dd_bg(slide, d.bg)
        rect(slide, 0 if flip else 6.75, 0, W - 6.75, H, k.deep)
        text(slide, x - .1, .9, 5.2, t[1], title, t[0], d.ink, d, True)
        if lead:
            text(slide, x - .1, 1.2 + t[1], 5.2, s[1], lead, s[0], d.muted, d)
        block(slide)
    return draw


def _statement(slide, k: Deck, d, i, title, big, small):
    """One thought for the whole slide."""
    e = toned(d, k.deep if (k.seed + i) % 2 else d.bg)
    b = fit(big, 11.2, 3.1, (56, 52, 48, 44, 40, 36, 32, 28, 25), bold=True)
    s = fit(small, 9.4, 1.6, (24, 22, 20, 18, 17)) if small else (20, 0.0)
    if b is None or s is None:
        return None

    def draw():
        dd_bg(slide, e.bg)
        text(slide, .8, .62, 11.4, .5, title, 22, d.accent, e)
        text(slide, .8, 1.75, 11.5, b[1], big, b[0], e.ink, e, True)
        if small:
            text(slide, .8, 1.75 + b[1] + .3, 9.6, s[1], small, s[0], e.muted, e)
        _foot(slide, k, e, i)
    return draw


def _full(slide, k: Deck, d, i, title, points, lead, kind, turn):
    """Task and summary: the second background over the whole slide."""
    e = toned(d, k.deep)
    w = 11.55
    t = fit(title, w, 1.0, (42, 38, 34, 30, 27, 24, 21), bold=True)
    s = fit(lead, w, 1.3, (21, 20, 18, 17, 16)) if lead else (20, 0.0)
    if t is None or s is None:
        return None
    y = .6 + t[1] + (s[1] + .05 if lead else 0) + .4
    box = Box(.9, y, w, 6.65 - y)
    items = [("", p) for p in points]
    block = _lines(items, box, k, e) if kind == "task" else listing(points, box, k, e, turn)
    if block is None:
        return None

    def draw():
        dd_bg(slide, e.bg)
        text(slide, .8, .6, w + .1, t[1], title, t[0], e.ink, e, True)
        if lead:
            text(slide, .8, .65 + t[1], w + .1, s[1], lead, s[0], e.muted, e)
        block(slide)
        _foot(slide, k, e, i)
    return draw


# --- one content slide -------------------------------------------------------

def _main(sd: dict, points: list[str], box: Box, k: Deck, d, turn: int, split: bool = False):
    visual = sd.get("visual") or {}
    kind, data = visual.get("type"), visual.get("data") or {}
    if sd.get("code") and not visual:
        return _code(sd["code"], box, k, d)
    if kind == "table":
        rows = [[_plain(c) for c in r] for r in [data.get("headers") or []] + list(data.get("rows") or [])]
        return table(rows, box, k, d, turn) if len(rows) > 1 and rows[0] else None
    if kind == "comparison":
        items, crit = data.get("items") or [], [_plain(c) for c in data.get("criteria") or []]
        if not items or not crit:
            return None
        names = [_plain(x.get("name")) for x in items]
        vals = [([_plain(v) for v in x.get("values") or []] + [""] * len(crit))[:len(crit)] for x in items]
        done = duel(names, crit, vals, box, k, d) if len(items) == 2 and not split else None
        return done or table([[""] + names] + [[c] + [v[j] for v in vals] for j, c in enumerate(crit)], box, k, d, turn)
    if kind == "process":
        steps = [(_plain(s.get("title")), _plain(s.get("description"))) for s in data.get("steps") or [] if isinstance(s, dict)]
        steps = [s for s in steps if s[0]]
        return process(steps, box, k, d, turn) if len(steps) > 1 else None
    if kind:
        from app import export_builder as eb
        h = eb._estimate_pptx_visual_height(visual)
        if not h or h > box.h + .05 or box.x > 1:
            return None
        return lambda slide: eb._pptx_visual_block(slide, box.y + (box.h - h) * .3, box.w, visual, dd._rgb(d.accent),
                                                   dd._rgb(d.accent_soft), dd._rgb(d.ink))
    if sd.get("kind") == "formula" or sum("$" in str(p) for p in sd.get("bullet_points") or []) * 2 > len(points) > 0:
        done = _formula([str(p) for p in sd.get("bullet_points") or []], box, k, d)
        if done:
            return done
    return listing(points, box, k, d, turn) if points else None


def draw(slide, k: Deck, sd: dict, i: int, total: int, label: str, image_path: str | None = None) -> str | None:
    """Draws the slide and returns the layout's name, or None with nothing drawn."""
    d, title = k.d, _plain(sd.get("title"))
    points = [p for p in map(_plain, sd.get("bullet_points") or []) if p]
    body = _plain(sd.get("body"))
    call = sd.get("callout") if isinstance(sd.get("callout"), dict) else {}
    note = _plain(call.get("text"))
    visual, kind = sd.get("visual"), str(sd.get("kind") or "").lower()
    credit = str((sd.get("image") or {}).get("credit") or "") if isinstance(sd.get("image"), dict) else ""
    if (visual or {}).get("type") == "figure" and visual.get("image") and not image_path:
        path = os.path.join(os.path.dirname(__file__), "..", str(visual["image"]).lstrip("/"))
        if os.path.exists(path):
            image_path, credit, visual = path, _plain(visual.get("caption")), None
            sd = {**sd, "visual": None}
            if not points:
                points, body = [body or title], ""
    if k.plan:
        from app import deck_canvas
        name = deck_canvas.draw(slide, k, sd, i, points, title, body, note, image_path, credit)
        if name:
            return name
    turn = k.seed + i
    plain = not visual and not sd.get("code") and not image_path and kind != "formula" and not any("$" in str(p) for p in points)

    if plain:
        done = None
        lead = " ".join(x for x in (body, note) if x)
        if kind == "intro" and i == 0:
            done, name = (_opening(slide, k, d, i, title, points, lead)
                          or _opening(slide, k, d, i, title, points, body)), "opening"
        elif kind in ("task", "summary") and points:
            done, name = (_full(slide, k, d, i, title, points, lead, kind, turn)
                          or _full(slide, k, d, i, title, points, body, kind, turn + 1)), kind
        elif len(points) <= 1 and (points or body):
            done, name = _statement(slide, k, d, i, title, points[0] if points else body, body if points else note), "statement"
        if done:
            done()
            return name

    figure = (visual or {}).get("type") in ("chart", "figure")
    for wide in ((True,) if figure or image_path else (False, True)):
        box = _box(k.look, wide)
        lead, head = body, ""
        if (visual or sd.get("code")) and points:
            head = " · ".join(points)
            if len(head) > 80:
                head = points[0]
        # The text around the block gets smaller, then shorter, until the block is easy to read.
        chosen = None
        for drop, most in ((0, 24), (0, 20), (0, 18), (1, 20), (2, 20)):
            if chosen and drop:
                break
            top = head if drop == 0 else ""
            low = note if drop < 2 else ""
            tw = box.w
            a = fit(top, tw, .9, (24, 22, 20, 18), bold=True) if top else (20, 0.0)
            b = fit(lead, tw, 1.75, [x for x in (24, 22, 20, 19, 18, 17, 16) if x <= most]) if lead else (20, 0.0)
            c = fit(low, tw, .95, (20, 18, 17, 16), bold=True) if low else (18, 0.0)
            if None in (a, b, c):
                continue
            # this composition sets the explanation beside the title
            beside = lead if k.look == "split" and lead and fit(lead, 5.4, 1.45, (20, 19, 18, 17, 16)) else ""
            if beside:
                b = (b[0], 0.0)
            up = a[1] + b[1] + (.3 if top or b[1] else 0)
            down = c[1] + .45 if low else 0
            inner = Box(box.x, box.y + up, box.w - (5.6 if image_path else 0), box.h - up - down)
            block = _main(sd, points, inner, k, d, turn) if inner.h > .9 else None
            if block is None:
                continue
            size = getattr(block, "pt", 20)
            if chosen is None or size > chosen[0]:
                chosen = size, block, top, low, a, b, c, beside, inner
            if size >= 20:
                break
        if chosen:
            _, block, top, low, a, b, c, beside, inner = chosen
            _frame(slide, k, d, i, title, wide, beside)
            if top:
                text(slide, box.x - .1, box.y - .05, tw + .1, a[1], top, a[0], d.accent, d, bold=True)
            if lead and not beside:
                text(slide, box.x - .1, box.y - .05 + a[1], tw + .1, b[1], lead, b[0], d.muted, d)
            block(slide)
            if image_path:
                _photo(slide, image_path, Box(box.x + box.w - 5.3, inner.y, 5.3, inner.h - .45), credit, d)
            if low:
                y = box.y + box.h - c[1] - .2
                rule(slide, box.x, y - .02, box.w, d.hairline)
                text(slide, box.x - .1, y + .1, box.w + .1, c[1], low, c[0], d.accent, d, bold=True)
            return str((visual or {}).get("type") or ("code" if sd.get("code") else "picture" if image_path else "list"))
    return None


def _photo(slide, path, box: Box, credit, d):
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
    s = min(box.w / w, box.h / h)
    x, y = box.x + (box.w - w * s) / 2, box.y + (box.h - h * s) / 2
    art = _line_art(path, d.ink)
    if art is None and path.lower().endswith(".png"):   # a coloured diagram needs its white paper
        rect(slide, x - .1, y - .1, w * s + .2, h * s + .2, "#FFFFFF")
    slide.shapes.add_picture(art or path, Inches(x), Inches(y), Inches(w * s), Inches(h * s))
    if credit:
        pt, th = fit(credit, box.w, .7, (14, 13, 12, 11, 10)) or (10, .5)
        text(slide, box.x, y + h * s + .08, box.w, th, credit, pt, d.muted, d, align=CENTER)


# --- covers --------------------------------------------------------------------

def cover(slide, k: Deck) -> None:
    d, title, desc = k.d, k.name, _plain(k.content.get("description"))
    meta = dd._meta(k.content)[2]
    agenda = [x for x in (_plain(s.get("title")) for s in k.content.get("slides") or []) if x][:5]
    if k.plan:
        from app import deck_canvas
        if deck_canvas.cover(slide, k, title, desc, meta, agenda):
            return
    e = toned(d, k.deep)
    huge = (92, 84, 76, 68, 60, 54, 48, 42, 36, 31, 27)

    def head(x, y, w, h, q, sizes=huge, align=LEFT, low=False):
        """Title and description in a w x h field; returns where they end."""
        t = fit(title, w, h * .7, sizes, bold=True) or (sizes[-1], h * .7)
        s = (fit(desc, w * .85, h - t[1] - .2, (24, 22, 20, 18, 16, 14)) or (14, h * .3)) if desc else (18, 0.0)
        top = y + (max(0, h - t[1] - s[1] - .2) if low else 0)
        text(slide, x - .1, top, w + .1, t[1], title, t[0], q.ink, q, True, align)
        sx = x if align == LEFT else x + w * .075
        text(slide, sx - .1, top + t[1] + .2, w * .85 + .1, s[1], desc, s[0], q.muted, q, align=align)
        return top + t[1] + s[1] + .2

    def small(x, y, w, q, align=LEFT):
        text(slide, x - .1, y, w + .1, .42, meta, 18, q.muted, q, align=align)

    def plan(x, y, w, h, q, pt=22, ruled=False):
        """What the lesson goes through: the titles of the slides."""
        step = min(.95, h / max(1, len(agenda)))
        for j, item in enumerate(agenda):
            got = fit(item, w - .65, step, (pt, 20, 18, 17, 16, 15, 14)) or (14, step)
            top = y + step * j
            if ruled and j:
                rule(slide, x, top, w, q.hairline)
            text(slide, x - .1, top + .08, .65, .45, str(j + 1), got[0], q.accent, q, True)
            text(slide, x + .55, top + .08, w - .55, got[1], item, got[0], q.ink, q)

    if k.look == "side":
        dd_bg(slide, d.bg)
        rect(slide, 0, 0, 7.1, H, k.deep)
        small(.9, .8, 5.6, e)
        head(.9, 2.1, 5.6, 4.5, e, huge[3:])
        plan(7.8, 2.2, 4.7, 4.4, d)
    elif k.look == "rule":
        dd_bg(slide, d.bg)
        rule(slide, .9, .8, 11.55, d.ink, .02)
        small(.9, .95, 11, d)
        head(.9, 1.95, 11.5, 3.3, d)
        rule(slide, .9, 5.55, 11.55, d.hairline)
        n = min(4, len(agenda))
        for j, item in enumerate(agenda[:n]):
            w = 11.55 / n
            got = fit(item, w - .35, 1.0, (18, 17, 16, 15, 14)) or (14, 1.0)
            text(slide, .8 + j * w, 5.75, w - .25, got[1], item, got[0], d.muted, d)
    elif k.look == "split":
        dd_bg(slide, d.bg)
        small(.9, .8, 6, d)
        rule(slide, .9, 3.05, 11.55, d.accent, .03)
        t = fit(title, 11.5, 1.6, (72, 64, 56, 48, 42, 36, 31, 27), bold=True) or (27, 1.6)
        text(slide, .8, 2.85 - t[1], 11.7, t[1], title, t[0], d.ink, d, True)
        s = fit(desc, 4.7, 3.2, (24, 22, 20, 18, 16)) or (16, 3.2)
        text(slide, .8, 3.4, 4.8, s[1], desc, s[0], d.muted, d)
        plan(6.95, 3.4, 5.5, 3.3, d, 20)
    elif k.look == "number":
        dd_bg(slide, k.deep)
        small(.9, .8, 11.5, e, CENTER)
        t_end = head(1.6, 2.1, 10.1, 3.6, e, huge[1:], CENTER)
        rule(slide, W / 2 - .6, min(6.4, t_end + .35), 1.2, d.accent, .03)
    elif k.look == "band":
        dd_bg(slide, d.bg)
        rect(slide, 0, 0, W, 4.35, k.deep)
        small(.9, .6, 11.5, e)
        t = fit(title, 11.5, 2.7, huge, bold=True) or (27, 2.7)
        text(slide, .8, 4.05 - t[1], 11.7, t[1], title, t[0], e.ink, e, True)
        s = fit(desc, 9.5, 1.9, (26, 24, 22, 20, 18, 16)) or (16, 1.9)
        text(slide, .8, 4.75, 9.7, s[1], desc, s[0], d.muted, d)
    else:
        dd_bg(slide, d.bg)
        small(.9, .8, 11.5, d)
        head(.9, 2.0, 11.2, 4.5, d, low=True)
