"""Catch and repair mixed-language text in generated materials.

The model regularly leaks a neighbouring language into the output: Tajik
words into a Russian lesson, Uzbek or Russian words into a Tajik one.
Prompt rules alone have not stopped it, and the review pass that existed
ran only for Tajik and only on a short list of words.

This module finds such strings deterministically - letters and words that
cannot belong to the target language - and sends only those strings back
to the model to be rewritten, so the extra call happens only when needed
and stays small.
"""
import json
import re

from app.logger import get_logger

logger = get_logger(__name__)

# Keys whose values are not prose in the lesson language.
_SKIP_KEYS = {
    "code", "latex", "formula", "language", "template", "variant", "subject", "grade",
    "level", "image", "image_url", "url", "src", "icon", "color", "type", "id", "kind",
    "correct_index", "answer_key",
}

_WORD = re.compile(r"[A-Za-z\u0400-\u04ff]+")

_FORMULA = re.compile(r"\$[^$]*\$")

# Letters that exist in Tajik (and Uzbek) Cyrillic but never in Russian.
_TAJIK_LETTERS = set("ҳқғҷӣӯўҲҚҒҶӢӮЎ")
# Russian letters that the Tajik alphabet does not have.
_RUSSIAN_ONLY = set("ыщьцЫЩЬЦ")

# Tajik/Persian function words that have no place in Russian prose.
_TAJIK_WORDS_IN_RUSSIAN = {"ва", "аз", "барои", "бо", "ки", "ин", "мебошад", "аст", "дарс", "мавзӯъ"}

# Russian words that leak into Tajik text (no Russian-only letter to give them away).
_RUSSIAN_WORDS_IN_TAJIK = {
    "и", "в", "с", "что", "это", "для", "как", "или", "также", "является", "являются",
    "который", "которые", "может", "пример", "вопрос", "ответ", "урок", "ученик",
    "ученики", "учитель", "условие", "переменная",
}

# Uzbek words that read almost like Tajik but are not.
_UZBEK_WORDS = {
    "учун", "билан", "бўлади", "бўлиб", "бўлиш", "қилиш", "қилади", "эмас", "бошқа",
    "жуда", "кўп", "кайси", "қайси", "бир", "бу", "шу", "ушбу", "қандай",
    "ҳамда", "имконияти", "шаклида",
}
_UZBEK_SUFFIXES = ("нинг", "ларни", "ларга", "ларда", "лардан", "ларнинг")


def _foreign_words(text: str, language: str) -> list[str]:
    found: list[str] = []
    text = _FORMULA.sub(" ", text)
    for match in _WORD.finditer(text):
        word = match.group()
        if len(word) == 1 and (text[match.start() - 1:match.start()].strip() or text[match.end():match.end() + 1].strip()):
            continue  # the Tajik "-и" of "20%-и", a unit in "м/с", a label "в)"
        low = word.lower()
        bad = False
        if language == "Русский":
            bad = any(ch in _TAJIK_LETTERS for ch in word) or low in _TAJIK_WORDS_IN_RUSSIAN
        elif language == "Таджикский":
            if any(ch in _RUSSIAN_ONLY for ch in word):
                # Russian-only letters; a Latin/Russian proper name could carry
                # them too, so capitalised words are left alone.
                bad = not word[0].isupper()
            bad = (bad or "ў" in low or low in _UZBEK_WORDS or low in _RUSSIAN_WORDS_IN_TAJIK
                   or (len(low) > 5 and low.endswith(_UZBEK_SUFFIXES)))
        elif language in ("English", "Английский"):
            bad = bool(re.search(r"[\u0400-\u04ff]", word))
        if bad and word not in found:
            found.append(word)
    return found


def find_mixed(content, language: str) -> list[dict]:
    """Every prose string with words from another language, as
    {"path": JSON pointer, "text": ..., "foreign_words": [...]}."""
    out: list[dict] = []

    def walk(value, path: str, key: str):
        if isinstance(value, str):
            if key in _SKIP_KEYS or len(value) < 3:
                return
            words = _foreign_words(value, language)
            if words:
                out.append({"path": path, "text": value, "foreign_words": words})
        elif isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, f"{path}/{i}", key)
        elif isinstance(value, dict):
            for k, v in value.items():
                token = str(k).replace("~", "~0").replace("/", "~1")
                walk(v, f"{path}/{token}", str(k))

    walk(content, "", "")
    return out


_LANG_NAMES = {"Русский": "Russian", "Таджикский": "Tajik", "English": "English", "Английский": "English"}
_MAX_STRINGS_PER_CALL = 40


async def enforce(content: dict, language: str, topic: str, material_type: str) -> dict:
    """Rewrite every mixed-language string in `content` into `language`.
    At most two rounds; on any failure the content is returned as it is."""
    lang_name = _LANG_NAMES.get(language)
    if not lang_name or not isinstance(content, dict):
        return content
    from app import ai_service  # late: ai_service imports this module

    for round_no in (1, 2):
        mixed = find_mixed(content, language)
        if not mixed:
            return content
        logger.info(
            f"Language guard round {round_no}: {len(mixed)} mixed string(s) in {material_type} "
            f"({lang_name}) e.g. {mixed[0]['foreign_words'][:5]}"
        )
        batch = mixed[:_MAX_STRINGS_PER_CALL]
        banned = ", ".join(sorted({w for m in batch for w in m["foreign_words"]})[:60])
        system_prompt = (
            f"You are a careful {lang_name} language editor for school materials. Return ONLY valid JSON."
        )
        user_prompt = f"""These strings come from a school {material_type} about "{topic}" that must be written \
entirely in {lang_name}. Each one contains words from another language (listed in "foreign_words") - Russian, \
Tajik, Uzbek or another neighbouring language.

Rewrite EACH string completely in natural, correct, school-level {lang_name}:
- same meaning, same facts, roughly the same length;
- keep markdown, line breaks, numbering, numbers, formulas and code exactly;
- replace every foreign word with the normal {lang_name} word; for a person or place name use its usual \
{lang_name} spelling;
- do not add explanations.

These exact words are NOT {lang_name} and must not appear anywhere in your result: {banned}.

Return exactly: {{"fixes": [{{"path": "<the same path>", "new": "<the rewritten string>"}}]}} with one entry per string.

Strings:
{json.dumps(batch, ensure_ascii=False)}"""
        try:
            result = await ai_service._call_ai(
                system_prompt, user_prompt, language,
                log_label=f"language-guard {material_type} topic={topic[:50]}",
                max_tokens=4000,
            )
        except Exception as e:
            logger.warning(f"Language guard call failed, keeping content: {str(e)[:200]}")
            return content
        fixes = result.get("fixes") if isinstance(result, dict) else None
        if not isinstance(fixes, list) or not fixes:
            continue
        wanted = {m["path"] for m in batch}
        fixes = [f for f in fixes if isinstance(f, dict) and f.get("path") in wanted
                 and isinstance(f.get("new"), str) and f["new"].strip()]
        content, applied = ai_service._apply_fixes(content, fixes)
        logger.info(f"Language guard round {round_no}: {applied}/{len(batch)} string(s) rewritten")
    left = find_mixed(content, language)
    if left:
        logger.warning(f"Language guard: {len(left)} string(s) still mixed in {material_type} "
                       f"({lang_name}): {[m['foreign_words'] for m in left][:5]}")
    return content
