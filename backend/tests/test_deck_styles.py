"""Every look, palette and block: nothing leaves the slide, no text is lost or set too small.

Run: python -m tests.test_deck_styles   (from backend/, no AI, no database)
"""
import random
import sys

from pptx import Presentation

from app import deck_canvas, deck_styles, topic_design
from app.export_builder import _math_plain, build_presentation_pptx
from app.figure_builder import _circuit_labels

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LONG = "Растаниҳо дар рӯшноӣ аз гази карбонат ва об моддаҳои органикӣ месозанд ва оксиген хориҷ мекунанд."
T = {"type": "table", "data": {"headers": ["Истилоҳ", "Маъно", "Мисол"], "rows": [
    ["Хлорофилл", "моддаи сабзи барг", "барги сабз"], ["Глюкоза", "қанди одӣ", "ангур"], ["Оҳар", "захираи ғизо", "картошка"]]}}
C = {"type": "comparison", "data": {"criteria": ["Манбаи энергия", "Ҷой"], "items": [
    {"name": "Автотроф", "values": ["нури офтоб", "растаниҳо"]}, {"name": "Гетеротроф", "values": ["ғизои тайёр", "ҳайвонот"]}]}}


def steps(n):
    return {"type": "process", "data": {"steps": [{"title": f"Қадами {i}", "description": "маводро бо диққат мехонем"} for i in range(1, n + 1)]}}


SLIDES = [
    dict(title="Мо имрӯз чиро меомӯзем", kind="intro", bullet_points=["Фотосинтез чист", "Барои чӣ лозим аст"], body=LONG),
    dict(title="Калимаҳои асосӣ", kind="concepts", bullet_points=["Оҳар — захираи ғизо", "Хлорофилл — моддаи сабз", "Глюкоза — қанди одӣ"], body=LONG,
         callout={"kind": "fact", "text": "Хлорофилл рангашро аз магний мегирад."}),
    dict(title="Ҷараёни пурраи фотосинтез дар барги растаниҳои сабз", kind="explanation", bullet_points=["Нур корро оғоз мекунад"], body=LONG, visual=steps(4)),
    dict(title="Панҷ қадам", kind="explanation", bullet_points=["Тартиб муҳим аст"], body="", visual=steps(5)),
    dict(title="Ҷадвал", kind="explanation", bullet_points=["Се истилоҳ"], body=LONG, visual=T),
    dict(title="Муқоиса", kind="explanation", bullet_points=["Ду гурӯҳ"], body=LONG, visual=C),
    dict(title="Фикри асосӣ", kind="explanation", bullet_points=["Бе нур фотосинтез намегузарад"], body=LONG),
    dict(title="Формула", kind="formula", bullet_points=["$6CO_2 + 6H_2O = C_6H_{12}O_6 + 6O_2$", "Муодилаи умумӣ"], body=""),
    dict(title="Панҷ далел", kind="explanation", bullet_points=[LONG[:58]] * 5, body=LONG),
    dict(title="Код", kind="example", bullet_points=[], body="Барнома", code={"language": "python", "snippet": "for i in range(3):\n    print(i)", "explanation": "Рақамҳоро чоп мекунад"}),
    dict(title="Вазифаи синфӣ", kind="task", bullet_points=["Номбар кунед: шароитҳо", "Расм кашед", "Муқоиса кунед"], body=LONG),
    dict(title="Хулоса", kind="summary", bullet_points=["Нур лозим аст", "Глюкоза ҳосил мешавад", "Оксиген хориҷ мешавад"], body=LONG),
]

fails, old = [], 0
random.seed(1)
palettes = list(topic_design.PALETTES)
jobs = [(look, palettes[(i * 6 + j) % 10], j) for i, look in enumerate(deck_styles.LOOKS) for j in range(5)]


def composed(n, j):
    """Compositions as the model draws them, and careless ones: colliding
    areas, planes under half a word, unreadable colours, missing parts."""
    r = random.Random(j)
    v = lambda a, b: round(r.uniform(a, b), 1)
    colour = lambda: "#%06x" % r.randrange(1 << 24)

    def page(i):
        shapes = [[r.choice(["plane", "line"]), colour(), v(-5, 90), v(-5, 50), v(.2, 100), v(.2, 56)] for _ in range(r.randrange(7))]
        tidy = [[5, 5, 60, 9, "l"], [5, 15, 60, 10, "l"], [5, 27, 88, 24]]
        turned = [[62, 6, 32, 16, "r"], [62, 24, 32, 20, "r"], [5, 6, 52, 44]]
        low = [[5, 41, 60, 10, "l"], [5, 5, 60, 10, "l"], [5, 17, 88, 23]]
        t, x, m = r.choice([tidy, turned, low]) if r.random() < .6 else ([v(0, 80), v(0, 45), v(5, 95), v(2, 50), "c"], [v(0, 80), v(0, 45), v(5, 95), v(2, 50)], [v(0, 80), v(0, 45), v(5, 95), v(2, 50)])
        out = {"s": shapes, "t": t, "x": x, "m": m, "how": r.choice(["rows", "columns", "blocks", "numbers", "path", "down", "ruled", "filled", "bands", 7])}
        if r.random() < .3:
            out["bg"] = colour()
        if r.random() < .1:
            out.pop(r.choice(["t", "x", "m"]))
        return out if r.random() < .95 else r.choice([None, "x", {"t": "?"}])
    return {"idea": "x", "bg": colour(), "ink": colour(), "accent": colour(), "head": r.choice(["Cambria", "Comic Sans MS"]), "body": "Calibri",
            "cover": page(-1), "slides": [page(i) for i in range(n)]}


jobs += [("canvas", palettes[j % 10], j) for j in range(40)]
drawn = [0, 0]
for look, palette, j in jobs:
    slides = SLIDES[j % 12:] + SLIDES[:j % 12]
    title = ["Фотосинтез", "Обҳои дохилии Тоҷикистон ва аҳамияти онҳо барои кишоварзӣ"][j % 2]
    deck = dict(title=title, description=LONG, subject="Биология", grade="6 класс", language="Таджикский",
                design={"palette": palette, "look": look, "face": j}, slides=slides)
    if look == "canvas":
        plan = deck_canvas.clean(composed(len(slides), j), len(slides))
        if plan is None:
            fails.append(f"composition {j} was thrown away whole")
            continue
        deck["design"] = {"canvas": plan}
    prs = Presentation(build_presentation_pptx(deck))
    where = f"{look}/{palette}"
    for n, slide in enumerate(prs.slides):
        words = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
        if n:
            sd = slides[n - 1]
            name = slide._element.cSld.get("name")
            if name in ("cards", "visual", "formula"):
                old += 1
                fails.append(f"{where} slide {n} '{sd['title']}' fell back to the ordinary renderer")
            for part in [sd["title"], sd["body"]] + ([] if sd["kind"] == "formula" else [p.split(" — ")[0].split(": ")[0] for p in sd["bullet_points"]]):
                if part and part not in words:
                    fails.append(f"{where} slide {n} lost: {part[:50]}")
        if any(s.shape_type == 13 for s in slide.shapes) and not (n and slides[n - 1]["kind"] == "formula"):
            fails.append(f"{where} slide {n} has a decorative picture")
        placed, planes = [], []
        for s in slide.shapes:
            if not (s.has_text_frame and s.text_frame.text.strip()):
                if s.shape_type == 1 and s.fill.type == 1:
                    planes.append((s.left / 914400, s.top / 914400, s.width / 914400, s.height / 914400, "#" + str(s.fill.fore_color.rgb)))
                continue
            if look == "canvas":
                x, y, w = (v / 914400 for v in (s.left, s.top, s.width))
                p = s.text_frame.paragraphs[0]
                pt, words_ = p.font.size.pt, s.text_frame.text
                h = deck_styles.lines(words_, w - .2, pt) * pt * 1.2 / 72
                used = min(w - .2, len(words_) * pt * .5 / 72)
                left = x + .1 + (0 if p.alignment in (None, 1) else (w - .2 - used) / (2 if p.alignment == 2 else 1))
                me = (left, y + .06, used, h, words_)
                for q in placed:
                    if me[0] < q[0] + q[2] - .05 and q[0] < me[0] + me[2] - .05 and me[1] < q[1] + q[3] - .06 and q[1] < me[1] + me[3] - .06:
                        fails.append(f"{where} {j} slide {n} overlap: {words_[:30]} / {q[4][:30]}")
                placed.append(me)
                at = (left + used / 2, y + .06 + h / 2)
                under = "#" + str(slide.background.fill.fore_color.rgb)
                for a, b, c, e, color in planes:
                    if a <= at[0] <= a + c and b <= at[1] <= b + e:
                        under = color
                if deck_canvas.contrast("#" + str(p.font.color.rgb), under) < 3.4:
                    fails.append(f"{where} {j} slide {n} hard to read: {words_[:30]} {p.font.color.rgb} on {under} {slide._element.cSld.get("name")}")
            if True:
                x, y, w = (v / 914400 for v in (s.left, s.top, s.width))
                pt = s.text_frame.paragraphs[0].font.size.pt
                need = deck_styles.lines(s.text_frame.text, (w - .2), pt) * pt * 1.33 / 72 + .05
                if y + need > 7.55 or x < -.01 or x + w > 13.4:
                    fails.append(f"{where} slide {n} leaves the slide: {s.text_frame.text[:40]}")
                if pt < 12 and len(s.text_frame.text) > 2:
                    fails.append(f"{where} slide {n} too small ({pt}): {s.text_frame.text[:40]}")

# a composition damaged after it was made must not cost the teacher the file
for harm in (lambda p: p.update(bg="#1$2B33"), lambda p: p.pop("ink"), lambda p: p["slides"][2]["s"].append(["red"]), lambda p: p.update(slides="x")):
    plan = deck_canvas.clean(composed(12, 3), 12)
    plan["slides"] = [x or {"s": [], "t": [5, 5, 60, 9, "l"]} for x in plan["slides"]]
    harm(plan)
    try:
        build_presentation_pptx(dict(title="Т", language="Таджикский", subject="Биология", grade="6 класс",
                                     design={"palette": "forest", "canvas": plan}, slides=SLIDES))
    except Exception as exc:
        fails.append(f"a damaged composition breaks the file: {exc}")
looks = {topic_design.choose("ocean")["look"] for _ in range(80)}
if looks != set(deck_styles.LOOKS):
    fails.append(f"new decks use only {looks}")
# seen in real decks: half a formula, and "switch" written under the resistor
for tex, want in ((r"$I = \dfrac{U}{R}$", "I = (U/R)"), (r"$20\times2$", "20×2")):
    if _math_plain(tex) != want:
        fails.append(f"{tex} reads as {_math_plain(tex)}")
for given in (["источник", "ключ", "лампа", "резистор"], ["калид", "лампа", "муқовимат", "манбаъ"]):
    source, resistor, lamp, switch = _circuit_labels(given)
    if (source[:2], resistor[:2], lamp[:2], switch[:2]) not in (("ис", "ре", "ла", "кл"), ("ма", "му", "ла", "ка")):
        fails.append(f"circuit labels {given} became {[source, resistor, lamp, switch]}")

print("\n".join(dict.fromkeys(fails)) or "", end="")
print(f"{'FAIL' if fails else 'PASS'}: {len(jobs)} decks, {len(jobs) * 13} slides, {len(fails)} problems")
sys.exit(bool(fails))
