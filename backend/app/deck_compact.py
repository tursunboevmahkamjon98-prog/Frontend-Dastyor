"""Short prompt and short answer format for presentations.

The old presentation prompt spent about 10 000 input and 8 000 output
tokens per deck: layout rules, JSON examples and long field names were
sent every time. Here the model only writes the lesson (short keys, one
fact per slide) and picks a palette for the topic;
expand() turns that into the usual slide schema, and the layout engine
(slide_layouts, topic_design) places everything.
"""

from __future__ import annotations

import json
import re

from app import topic_design

SOURCE_CHARS = 5000
MAX_TOKENS = 5000

_KINDS = ("intro", "concepts", "explanation", "formula", "example", "task", "summary")
_CALLOUTS = ("important", "remember", "fact", "why")

_LANG = {
    "Tajik": (
        "Plain literary Tajik as in school textbooks, correct ӣ ӯ ҳ ҷ қ ғ. No Russian or Uzbek words "
        "(кадом not кайси, шарт not условие, мисол not пример, тағйирёбанда not переменная). "
        "If unsure of a term, say it in simple words; never invent a word."
    ),
}


def system_prompt(lang_name: str) -> str:
    return (
        f"You are an experienced school teacher preparing slides. Write only in {lang_name}. "
        f"{_LANG.get(lang_name, '')} Return only one valid JSON object."
    )


def prompt(topic: str, subject: str, level: str, grade: str, lang_name: str, slide_count: int,
           source: str | None, previous: list[dict] | None, code_needed: bool,
           figures: list[tuple[str, str]] | None) -> str:
    kinds = ["words", '{"table":[["head1","head2"],["cell","cell"]]}',
             '{"compare":[["","A","B"],["criterion","about A","about B"]]}',
             '{"steps":[["name","short explanation"]]}',
             '{"chart":"bar|pie|line","x":["name"],"y":[1],"unit":"km"} only for real measured numbers']
    if figures:
        ids = "; ".join(f"{name} {hint}" for name, hint in figures)
        kinds.append('{"figure":"id","values":["labels"],"caption":"what it shows"} with id from: ' + ids)
    code = ('\n"code": only where the slide teaches it: {"lang":"python","src":"max 8 lines","say":"what it does"}.'
            if code_needed else "")
    before = ""
    if previous:
        before = ("\nThe teacher already has a deck on this topic, use other examples and slide titles than: "
                  + json.dumps(previous, ensure_ascii=False)[:500])
    book = ""
    if source:
        book = (f'\n\nTEXTBOOK (take facts, terms and examples from here; ignore it if it is not about "{topic}"):\n'
                f'"""\n{source[:SOURCE_CHARS]}\n"""')

    return f"""Topic: "{topic}". Subject: {subject}. Grade: {grade}. Level: {level}. Exactly {slide_count} slides for one lesson.

Order: what and why - key terms - one idea per slide - worked example - use in life - class task - summary.
Facts: write a date, number or name only if it is in the textbook text or you are certain of it; otherwise leave it out. Every sentence is about this topic, no general praise. Do not count words or draft: write the JSON directly.

Slides are read from the back of the class, so few words. Put an equation into "b", not into "f".

Slide keys:
"k": one of {"|".join(_KINDS)}
"t": short title
"b": 3-4 phrases, each up to 6 words; only 1 if the slide has "v"
"f": one full sentence with a fact or reason that is not in "b"
"n": note for the teacher, 1-2 sentences: a question for the class with its answer
"v": a picture of the content, on about half of the slides, one of:
{chr(10).join("  " + k for k in kinds[1:])}
"c": on at most 2 slides: ["{"|".join(_CALLOUTS)}","one short sentence"]{code}
Formulas in LaTeX between $ signs.

Look of this deck, chosen for the topic itself:
"palette": one of {"|".join(topic_design.PALETTES)}{before}{book}

JSON: {{"title":"...","desc":"one sentence","palette":"...","slides":[{{"k":"intro","t":"...","b":["..."],"f":"...","n":"..."}}]}}"""


def _s(value) -> str:
    return re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else (
        str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else "")


def _rows(value) -> list[list[str]]:
    if not isinstance(value, list):
        return []
    return [[_s(c) for c in row] for row in value if isinstance(row, list) and row]


def _number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    m = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)?)\s*%?\s*", str(value or ""))
    return float(m.group(1).replace(",", ".")) if m else None


def _visual(v) -> dict | None:
    """One compact visual as the block the exporters draw; None if it is unusable."""
    if not isinstance(v, dict):
        return None
    if v.get("type") and isinstance(v.get("data"), dict):
        return v
    if "table" in v:
        rows = _rows(v["table"])
        if len(rows) < 2 or len(rows[0]) < 2:
            return None
        width = len(rows[0])
        body = [(r + [""] * width)[:width] for r in rows[1:7]]
        return {"type": "table", "data": {"headers": rows[0], "rows": body}}
    if "compare" in v:
        rows = _rows(v["compare"])
        if len(rows) < 2 or len(rows[0]) < 3:
            return None
        names, body = rows[0][1:5], rows[1:7]
        return {"type": "comparison", "data": {
            "criteria": [r[0] for r in body],
            "items": [{"name": name, "values": [r[i + 1] if len(r) > i + 1 else "" for r in body]}
                      for i, name in enumerate(names)]}}
    if "steps" in v:
        steps = []
        for item in v["steps"] if isinstance(v["steps"], list) else []:
            pair = [_s(c) for c in item] if isinstance(item, list) else [_s(item)]
            if len(pair) > 1 and pair[1] and re.fullmatch(r"[\d.)\s]*", pair[0]):
                pair = pair[1:]  # the drawing numbers the steps itself
            if pair and pair[0]:
                steps.append({"title": pair[0], "description": pair[1] if len(pair) > 1 else ""})
        return {"type": "process", "data": {"steps": steps[:6]}} if len(steps) >= 2 else None
    if "chart" in v:
        names = [_s(x) for x in v.get("x") or []] if isinstance(v.get("x"), list) else []
        values = [_number(y) for y in v.get("y") or []] if isinstance(v.get("y"), list) else []
        if len(names) != len(values) or not 2 <= len(names) <= 8 or None in values:
            return None
        kind = v["chart"] if v["chart"] in ("bar", "pie", "line") else "bar"
        if kind == "pie" and (min(values) < 0 or sum(values) <= 0):
            kind = "bar"
        return {"type": "chart", "data": {"chart_type": kind, "categories": names,
                                          "series": [{"name": _s(v.get("unit")), "values": values}]}}
    if "figure" in v and _s(v["figure"]):
        values = v.get("values") if isinstance(v.get("values"), list) else []
        return {"type": "figure", "data": {"shape": _s(v["figure"]), "values": [_s(x) for x in values]},
                "caption": _s(v.get("caption"))}
    return None


def _slide(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title = _s(raw.get("t") or raw.get("title"))
    points = raw.get("b") if raw.get("b") is not None else raw.get("bullet_points")
    points = [p for p in map(_s, points if isinstance(points, list) else [points]) if p]
    body = _s(raw.get("f") or raw.get("body"))
    visual = _visual(raw.get("v") or raw.get("visual"))
    if not title or not (points or body or visual):
        return None
    kind = _s(raw.get("k") or raw.get("kind")).lower()
    if kind == "formula" and not any("$" in p for p in points):
        kind = "explanation"  # words set as a formula lose their spaces
    out = {
        "title": title,
        "kind": kind if kind in _KINDS else "explanation",
        "bullet_points": points[:2] if visual else points[:5],
        "body": body,
        "speaker_notes": _s(raw.get("n") or raw.get("speaker_notes")),
    }
    if visual:
        out["visual"] = visual
    c = raw.get("c") if not visual else None  # a table with a box above it leaves no room for either
    if isinstance(c, list) and len(c) == 2 and c[0] in _CALLOUTS and _s(c[1]):
        out["callout"] = {"kind": c[0], "text": _s(c[1])}
    elif isinstance(raw.get("callout"), dict):
        out["callout"] = raw["callout"]
    code = raw.get("code")
    if isinstance(code, dict) and (code.get("src") or code.get("snippet")):
        out["code"] = {"language": _s(code.get("lang") or code.get("language")) or "python",
                       "snippet": str(code.get("src") or code.get("snippet")),
                       "explanation": _s(code.get("say") or code.get("explanation"))}
    return out


def expand(raw: dict, topic: str, slide_count: int) -> dict:
    """The model's short answer as the full presentation schema."""
    slides = raw.get("slides") if isinstance(raw, dict) else None
    slides = [s for s in map(_slide, slides if isinstance(slides, list) else []) if s]
    if not slides:
        raise ValueError("Presentation came back without usable slides")
    if len(slides) > slide_count >= 2:
        slides = slides[:slide_count - 1] + slides[-1:]
    return {
        "title": _s(raw.get("title")) or topic,
        "description": _s(raw.get("desc") or raw.get("description")),
        "design": topic_design.choose(raw.get("palette")),
        "slides": slides,
    }
