"""Colours of a presentation, and its look when the model did not compose it.

Normally the model designs every deck itself (deck_canvas) and design["canvas"]
holds what it drew. If that request fails, the palette it named with the text
(see deck_compact) and one of the plain arrangements are used. deck_styles draws the slides. There are no
decorative pictures: a ready-made one rarely fits the topic, so only real
diagrams and photos of the lesson are shown. Decks saved without a
"design" key look as before.
"""

from __future__ import annotations

import random
import re
import zlib
from dataclasses import replace

from app import deck_design as dd
from app import deck_styles

# name: background, accent. Dark and quiet; the other tones are mixed from the
# two, so a palette stays one family. Every accent reads on its background.
_BASE = {
    "ocean": ("#0C1C28", "#6DB6DE"),
    "forest": ("#0F1D17", "#7FBC90"),
    "sunset": ("#21150F", "#E3935F"),
    "royal": ("#17142B", "#AB9CE8"),
    "crimson": ("#220F13", "#E07F85"),
    "sand": ("#1E1A11", "#D6B26E"),
    "graphite": ("#15191F", "#9DB2CB"),
    "rose": ("#21121B", "#DB92B2"),
    "space": ("#0A1026", "#8EA9F0"),
    "night": ("#0A1D1D", "#5FC4B6"),
}


def _tones(bg: str, accent: str) -> tuple[str, ...]:
    mix = deck_styles.mix
    ink = mix("#FFFFFF", bg, .05)
    return (bg, ink, mix(ink, bg, .3), accent, mix(accent, ink, .35), mix(bg, ink, .07), bg, mix(bg, ink, .2))


# background, text, quiet text, accent, light accent, panel, text on accent, lines
PALETTES: dict[str, tuple[str, ...]] = {name: _tones(*pair) for name, pair in _BASE.items()}


def _plan(own: dict) -> dict | None:
    """The model's composition, if every colour in it can still be read."""
    plan = own.get("canvas")
    if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list) or not plan["slides"]:
        return None
    pages = [p for p in [plan.get("cover"), *plan["slides"]] if p]
    try:
        colours = [plan["bg"], plan["ink"], plan["accent"], *(p["bg"] for p in pages if "bg" in p), *(s[0] for p in pages for s in p["s"])]
        sound = all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in colours) and all(isinstance(plan[k], str) for k in ("head", "body"))
    except (KeyError, TypeError, IndexError):
        return None
    return plan if sound else None


def _colours(own: dict) -> tuple[str, ...] | None:
    plan = _plan(own)
    if plan:
        tones = _tones(plan["bg"], plan["accent"])
        return (tones[0], plan["ink"], deck_styles.mix(plan["ink"], plan["bg"], .3), *tones[3:])
    return PALETTES.get(str(own.get("palette") or ""))


def choose(palette) -> dict:
    palette = str(palette or "").strip().lower()
    return {"palette": palette if palette in PALETTES else random.choice(list(PALETTES)),
            "look": random.choice(deck_styles.LOOKS), "face": random.randrange(len(deck_styles.FACES))}


def _of(content: dict) -> dict:
    d = content.get("design")
    return d if isinstance(d, dict) else {}


def apply(design: dd.Design | None, content: dict) -> dd.Design | None:
    """The subject's design recoloured with the topic's palette."""
    p = _colours(_of(content))
    if design is None or p is None:
        return design
    return replace(design, bg=p[0], ink=p[1], muted=p[2], accent=p[3], accent_dark=p[4], accent_soft=p[5],
                   on_accent=p[6], hairline=p[7], pattern_color=p[7], dark=True,
                   pattern="none" if design.pattern in ("grid", "dots") else design.pattern)


def deck(design: dd.Design | None, content: dict) -> deck_styles.Deck | None:
    """The deck's look, or None for decks saved before looks."""
    own = _of(content)
    if design is None or _colours(own) is None:
        return None
    look = own.get("look")
    if look not in deck_styles.LOOKS:
        look = deck_styles.LOOKS[zlib.crc32(str(content.get("title") or "").encode()) % len(deck_styles.LOOKS)]
    face = own.get("face")
    if not isinstance(face, int):
        face = zlib.crc32(str(content.get("title") or "").encode()) // 7
    return deck_styles.Deck(design, content, look, face, _plan(own))
