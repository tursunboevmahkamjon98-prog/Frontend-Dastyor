"""Read-only catalog for the school books kept in the local library folder.

The real library is organised as one folder per grade (e.g. "Синфи 5"), with
every subject's textbook sitting as a flat file inside it -- there are no
subject subfolders and filenames are inconsistent (typos, mixed Tajik /
Russian / transliterated spelling). Subjects are therefore detected from each
filename with a keyword map, not from the folder structure.

The catalog exposes metadata only. When a teacher's subject + grade resolves
to a book, its text is loaded into the existing short-lived ``book_sources``
store and the normal page/chapter selection and RAG generation flow is reused.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from pathlib import Path

from app import book_library_assemble, book_sources
from app.config import get_settings
from app.diagnostics import release_memory
from app.document_extract import extract_source_text
from app.logger import get_logger

logger = get_logger(__name__)

# Extracting a library book can mean OCR-ing a fully scanned textbook (one to
# a few minutes). book_sources' own store only caches that per user for 24h,
# so every teacher who opened the same book paid that cost again. This cache
# is keyed by book_id and never expires -- OCR for a given book runs once,
# ever, not once per selection. Invalidated automatically if the source PDF
# on disk changes (mtime no longer matches).
_EXTRACTION_CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache" / "book_extractions"

# Pre-extracted (OCR already run) results for the catalog, generated on a dev
# machine by scripts/seed_book_cache.py and committed to git -- a weak VPS
# running the live OCR pass itself for a fully-scanned textbook is slow
# enough that a reverse proxy in front of it gives up before the request
# comes back. A seeded book is instant on its very first real selection,
# anywhere, with no OCR ever running on the server at all. Not
# mtime-validated like _EXTRACTION_CACHE_DIR above (a committed seed and its
# committed source PDF change together, in the same commit, by construction);
# re-run the script and commit again if a seeded book's file is ever replaced.
_SEED_CACHE_DIR = Path(__file__).resolve().parent / "book_extraction_seed"

# book_library_chunks/ only exists where the split library was actually
# committed (see book_library_assemble.py's docstring for why it is split
# at all). When it is there, rebuild the real files from it and use THAT as
# the library root -- this is what makes a plain `git pull` self-sufficient
# on a fresh server, no BOOK_LIBRARY_DIR env var or manual file copy needed.
# Where it isn't there (this developer's own machine, with the real library
# already at its configured path), behaviour is unchanged.
_CHUNKS_DIR = Path(__file__).resolve().parent / "book_library_chunks"
_ASSEMBLED_DIR = Path(__file__).resolve().parent / "book_library_assembled"
if _CHUNKS_DIR.is_dir():
    book_library_assemble.assemble(_CHUNKS_DIR, _ASSEMBLED_DIR)

LIBRARY_ROOT = (
    _ASSEMBLED_DIR if _CHUNKS_DIR.is_dir()
    else Path(os.getenv("BOOK_LIBRARY_DIR", get_settings().BOOK_LIBRARY_DIR))
)
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}

_GRADE_RE = re.compile(r"(?:синф|класс|class|grade)\w*[\s_-]*([1-9]|1[01])\b", re.I)
_LEADING_NUMBER_RE = re.compile(r"([1-9]|1[01])\b")

_DIACRITICS = (("ё", "е"), ("ӣ", "и"), ("ӯ", "у"), ("ғ", "г"), ("ҳ", "х"), ("қ", "к"), ("ҷ", "ч"))


def _fold(value: str) -> str:
    # Filenames from Telegram/Word exports use "_" as a word separator
    # ("ЗАБОНИ_ТОҶИКӢ") -- without this no multi-word keyword below could
    # ever match them, which left whole batches of books with no subject.
    text = (value or "").casefold().replace("_", " ")
    for original, replacement in _DIACRITICS:
        text = text.replace(original, replacement)
    return " ".join(text.split())


# Every label the frontend's subject dropdown can send, mapped to a canonical
# bucket. The Russian and Tajik labels for the same subject share a bucket so
# either UI language resolves to the same textbooks.
SUBJECT_BUCKETS: dict[str, str] = {
    "Математика": "mathematics",
    "Алгебра": "algebra",
    "Геометрия": "geometry",
    "Информатика": "informatics",
    "Физика": "physics",
    "Химия": "chemistry",
    "Биология": "biology",
    "География": "geography",
    "Русский язык": "russian_language",
    "Английский язык": "english_language",
    "Таджикский язык": "tajik_language",
    "Таджикская литература": "literature",
    "История Таджикистана": "history_tajikistan",
    "Всемирная история": "history_world",
    "Адабиёт": "literature",
    "Забони тоҷикӣ": "tajik_language",
    "Забони русӣ": "russian_language",
    "Забони англисӣ": "english_language",
    "Забони арабӣ": "arabic",
    "Забони фаронсавӣ": "french",
    "Забони немисӣ": "german",
    "Санъат": "art_music",
    "Суруд ва мусиқӣ": "music",
    "Технология": "technology",
    "Интихоби касб": "career_choice",
    "Маърифати оиладорӣ": "family_studies",
    "Омодагии ибтидоии ҳарбӣ": "military_prep",
    "Ҳуқуқ": "law",
    "Табиатшиносӣ": "nature_study",
    "Тарбияи ҷисмонӣ": "pe",
    "Ҷомеашиносӣ": "social_studies",
    "Соати тарбиявӣ": "class_hour",
    "Синфҳои ибтидоӣ": "primary_school",
}

# Keyword stems (compared after `_fold`) used to spot each bucket inside a
# messy real-world filename. Order inside a tuple does not matter.
_BUCKET_KEYWORDS: dict[str, tuple[str, ...]] = {
    "mathematics": ("математик", "матиматик", "matimatik", "matematik"),
    "algebra": ("алгебр", "algebra"),
    "geometry": ("геометр", "геометрия", "geometri"),
    "informatics": ("иттилоот", "информатик", "informatik"),
    "physics": ("физик", "fizika"),
    "chemistry": ("хими", "ximiya", "chimiya"),
    "biology": ("биолог", "ботаник", "зоолог", "zoologiy", "zologiy", "biologiy"),
    "geography": ("географ", "geography"),
    "russian_language": (
        "русский язык", "русская реч", "руская реч", "рус.яз", "рус яз",
        "русский язик", "руский язык", "забони руси", "zaboni русси",
        "рохнамо руси",
    ),
    "english_language": ("англ", "english", "ангилис"),
    "tajik_language": (
        "забони точ", "забони тољ", "забони тоик", "zaboni tojik", "забони модари",
        "з. модари",
    ),
    "literature": ("адабиет", "адабийт", "adabiyot"),
    "history_tajikistan": (
        "таърихи точик", "таърихи халки точик", "таърихи х. точик",
        "таърихи х.точик", "tarixi tojik", "история таджик",
    ),
    "history_world": ("таърихи умум", "tarixi umumi", "история"),
    "social_studies": ("чомеашинос", "обществ", "одоби муошират", "иктисод"),
    "ecology": ("эколог", "ecology"),
    "technology": (
        "технология", "техналог", "таълими мехнат", "касбу хунар", "хунар",
        "техникаи бехатар", "накшакаши",
    ),
    # "анъат" also catches "Cанъат" typed with a Latin "C".
    "art_music": ("санъат", "анъат", "санат тасвир", "sanat va"),
    "music": ("суруд", "мусики"),
    "pe": ("тарбияи чисмони", "т.чисмони"),
    "law": ("хукук",),
    "arabic": ("забони араби", "з. араби", "з.араби"),
    "french": ("фаронсави", "франсави"),
    "german": ("немис", "неимис"),
    "career_choice": ("интихоби касб",),
    "family_studies": ("оиладори",),
    "military_prep": ("харби",),
    "nature_study": ("табиатшинос",),
    "class_hour": (
        "тарзи хаети солим", "тарзи хайети солим", "коидаи харакат",
        "соати тарбияв", "soati tarbiya",
    ),
    "primary_school": ("алифбо", "alifbo", "буквар", "bukvar"),
}


def _book_id(relative_path: str) -> str:
    return hashlib.sha256(relative_path.casefold().encode("utf-8")).hexdigest()[:32]


def _title(path: Path) -> str:
    value = path.stem.replace("_", " ").replace("-", " ")
    return " ".join(value.split())[:160] or "Book"


# Display cleanup for the public catalog -- files arrive named however a
# teacher or a Telegram channel saved them ("Algebra s10 САХИФА",
# "17,02,2020 Англиси синфи 7", "КОМБИНАТОРИКА (Восстановлен)").
# Dots may carry a stray space ("17. 04.2020"); commas may not, and must
# not be part of a longer comma list -- "5,6,7,8,9,10,11" is a grade list.
_DATE_RE = re.compile(
    r"(?<![\d,])(?:\d{1,2}\.\s?\d{1,2}\.\s?(?:\d{4}|\d{2})|\d{1,2},\d{1,2},(?:\d{4}|\d{2}))(?![\d,])\.?"
)
_LEADING_SPACED_DATE_RE = re.compile(r"^\d{2} \d{2} \d{4}\b")
_COPY_SUFFIX_RE = re.compile(r"(\s*\(\d\))+\s*$")
_JUNK_RE = re.compile(
    r"\((?:восстановлен|замима)\)|\b(?:сахифа|final|копия|форзац|ворд|таёр)\b",
    re.IGNORECASE,
)
# Abbreviations that keep their capitals when an ALL-CAPS title is re-cased.
_ABBREVIATIONS = {"ҶТ", "ЧТ", "ТХТ", "ТУ", "МТУА", "ИКТ", "А5"}


def _recase_if_shouting(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 4 or sum(c.isupper() for c in letters) / len(letters) < 0.7:
        return text
    words = []
    for word in text.split(" "):
        words.append(word if word.strip(".,()") in _ABBREVIATIONS else word.lower())
    out = " ".join(words)
    # Capitalise the first letter, not the first character ("1.олимпиада").
    for i, ch in enumerate(out):
        if ch.isalpha():
            return out[:i] + ch.upper() + out[i + 1:]
    return out


def clean_title(raw: str) -> str:
    """Readable catalog title from a raw filename-derived one. Conservative:
    only removes things that are never part of a real title."""
    text = " ".join((raw or "").replace("_", " ").split())
    text = _LEADING_SPACED_DATE_RE.sub("", text)
    text = _DATE_RE.sub("", text)
    text = _JUNK_RE.sub("", text)
    text = _COPY_SUFFIX_RE.sub("", text)
    text = " ".join(text.split()).strip(" .,-–—")
    text = _recase_if_shouting(text)
    return text or raw


_KIND_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("konspekt", ("конспект", "кониспект", "konspekt")),
    ("guide", ("рохнамо", "роҳнамо")),
    ("test", ("кори санчиш", "кори хатти", "тест", "олимпиад")),
    # "накшаи" (plan of), not "накша": "Накшакашӣ" is technical drawing.
    ("plan", ("накшаи", "нак.так", "план ")),
)


def resource_kind(title: str) -> str:
    """'konspekt' / 'guide' (a teacher's guide) / 'test' / 'plan' /
    'textbook' -- a small
    tag so a guide or a lesson-notes file is not mistaken for the
    textbook itself when both sit under the same subject and grade."""
    folded = _fold(title)
    for kind, keywords in _KIND_KEYWORDS:
        if any(_fold(k) in folded for k in keywords):
            return kind
    return "textbook"


def _grade_from_folder(name: str) -> str | None:
    match = _GRADE_RE.search(name)
    if match:
        return match.group(1)
    match = _LEADING_NUMBER_RE.search(name)
    return match.group(1) if match else None


def requested_grade_number(value: str | None) -> str | None:
    """Pull the leading grade number out of a UI value like "5 класс"."""
    if not value:
        return None
    match = _LEADING_NUMBER_RE.search(value)
    return match.group(1) if match else None


def _matched_buckets(filename: str) -> list[str]:
    folded = _fold(filename)
    return [bucket for bucket, keywords in _BUCKET_KEYWORDS.items()
            if any(_fold(keyword) in folded for keyword in keywords)]


# A rough content-type tag for the "other" (ungraded) bucket only -- it has
# no subject/grade to filter by, and grows every time someone drops a batch
# of school-administration files into "Умумӣ", so without some way to slice
# it the public resources page would just be a long unsorted list. Checked
# in this order (first keyword hit wins), not meant to be exhaustive.
_OTHER_DOC_TYPE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("guide", ("рохнамо", "роҳнамо")),
    ("plan", ("нак", "нақ")),
    ("instruction", ("дастур",)),
    ("regulation", ("низом", "конуни", "қонуни", "консепсия", "оиннома")),
    ("standard", ("стандарт",)),
    ("test", ("тест", "олимпиад")),
    ("admin", (
        "муовин", "директор", "равоншинос", "кабинет", "вазифа", "тавсия",
        "машварат", "протокол", "план", "журнал", "самообразован",
        "методобъед", "методобед", "хуҷҷат", "хучч", "барнома",
    )),
)


def _other_doc_type(filename: str) -> str:
    folded = _fold(filename)
    for doc_type, keywords in _OTHER_DOC_TYPE_KEYWORDS:
        if any(_fold(keyword) in folded for keyword in keywords):
            return doc_type
    return "misc"


def _subject_score(filename: str, bucket: str) -> int:
    folded = _fold(filename)
    keywords = _BUCKET_KEYWORDS.get(bucket, ())
    return sum(1 for keyword in keywords if _fold(keyword) in folded)


def _records(subject: str | None = None, grade: str | None = None) -> list[dict]:
    root = LIBRARY_ROOT.expanduser()
    if not root.exists() or not root.is_dir():
        return []

    bucket = SUBJECT_BUCKETS.get((subject or "").strip()) if subject else None
    wanted_grade = requested_grade_number(grade) if grade else None

    records: list[dict] = []
    for grade_dir in sorted(root.iterdir(), key=lambda path: path.name.casefold()):
        if not grade_dir.is_dir():
            continue
        grade_number = _grade_from_folder(grade_dir.name)
        # A folder with no grade of its own (e.g. "Умумӣ") holds material
        # that applies to every grade -- a specific grade filter narrows
        # grade-tagged folders, but must never hide these.
        if wanted_grade and grade_number is not None and grade_number != wanted_grade:
            continue
        try:
            paths = list(grade_dir.rglob("*"))
        except OSError:
            continue
        for path in paths:
            if not path.is_file() or path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
                continue
            buckets = _matched_buckets(path.stem)
            if bucket and bucket not in buckets:
                continue
            try:
                relative = path.relative_to(root).as_posix()
                size = path.stat().st_size
            except OSError:
                continue
            records.append({
                "id": _book_id(relative),
                "title": _title(path),
                "subject": subject or "",
                "buckets": buckets,
                "extension": path.suffix.casefold().lstrip("."),
                "size_bytes": size,
                "grade_hint": grade_number,
                # A folder with no grade of its own (e.g. "Умумӣ") holds
                # reference material -- laws, programs, lesson-plan
                # templates -- not a textbook a specific grade reads from.
                # The public resources page uses this to keep the two
                # apart instead of mixing them into one "books" list.
                "category": "book" if grade_number is not None else "other",
                "doc_type": _other_doc_type(path.stem) if grade_number is None else None,
                "relative_path": relative,
            })
    return records


def list_books(subject: str | None = None, grade: str | None = None) -> list[dict]:
    public_keys = ("id", "title", "subject", "extension", "size_bytes", "grade_hint", "category", "doc_type")
    return [{key: record[key] for key in public_keys} for record in _records(subject, grade)]


# A subject that, at some grades, genuinely has no textbook of its own
# because the curriculum splits it into other subjects instead (e.g.
# "Математика" becomes "Алгебра" + "Геометрия" from grade 7 on). Falling
# back to those rather than reporting "no book found" matches what a
# teacher actually wants: *a* math book for the class, not a dead end.
_SUBJECT_FALLBACKS: dict[str, tuple[str, ...]] = {
    "Математика": ("Алгебра", "Геометрия"),
}


def _find_best_single(subject: str | None, grade: str | None) -> dict | None:
    bucket = SUBJECT_BUCKETS.get((subject or "").strip())
    if not bucket:
        return None
    # Only grade-folder textbooks are auto-picked. "Умумӣ" (category
    # "other") is calendar plans, laws and admin templates -- it matches
    # every grade, so without this a plan like "Накшаи таквимии химия" was
    # being handed to the AI as the grade-1 chemistry textbook. A teacher
    # can still pick such a document by hand from list_books().
    candidates = [r for r in _records(subject, grade) if r["category"] == "book"]
    if not candidates:
        return None
    candidates.sort(key=lambda record: (
        -_subject_score(record["relative_path"], bucket),
        len(record["title"]),
        record["title"].casefold(),
    ))
    return candidates[0]


def resolvable_books() -> dict[str, dict]:
    """Every book find_best() can resolve to, across every (subject, grade)
    combo the live app offers -- used to warm the OCR/extraction cache for
    the whole catalog ahead of a teacher ever opening a given book."""
    subjects = list(SUBJECT_BUCKETS.keys())
    grades = [f"{i} класс" for i in range(1, 12)]
    books: dict[str, dict] = {}
    for subject in subjects:
        for grade in grades:
            best = find_best(subject, grade)
            if best and best["id"] not in books:
                books[best["id"]] = best
    return books


def find_best(subject: str | None, grade: str | None) -> dict | None:
    """Pick the single most likely textbook for a subject + grade pair.

    Returns ``None`` (not an error) when the subject is unrecognised or no
    file in the library matches it, even through a fallback -- callers
    decide how to surface that.
    """
    best = _find_best_single(subject, grade)
    if best is not None:
        return best
    for fallback in _SUBJECT_FALLBACKS.get((subject or "").strip(), ()):
        best = _find_best_single(fallback, grade)
        if best is not None:
            return best
    return None


def _record(book_id: str) -> tuple[dict, Path]:
    if not re.fullmatch(r"[0-9a-f]{32}", book_id or ""):
        raise book_sources.BookError("not_found")
    root = LIBRARY_ROOT.expanduser().resolve()
    for record in _records():
        if record["id"] != book_id:
            continue
        path = (root / record["relative_path"]).resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise book_sources.BookError("not_found") from exc
        if not path.is_file():
            raise book_sources.BookError("not_found")
        return record, path
    raise book_sources.BookError("not_found")


def file_path(book_id: str) -> tuple[dict, Path]:
    """Public-safe resolver: catalog metadata + the on-disk file for a book id.

    Thin wrapper around _record() so the no-login download endpoint reuses
    its id-format and path-traversal checks rather than duplicating them.
    """
    return _record(book_id)


# Rendered once per book (its first page, as a cover thumbnail) and cached
# here -- a sibling of _EXTRACTION_CACHE_DIR above, same mtime-validation
# idea, just storing a JPEG instead of extracted text. Not seeded in git
# like book_extraction_seed/: rendering one page with pdfium is cheap (no
# OCR involved), so the first real visit after a deploy pays for it once.
_COVER_CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache" / "book_covers"


def _cover_paths(book_id: str) -> tuple[Path, Path]:
    return _COVER_CACHE_DIR / f"{book_id}.jpg", _COVER_CACHE_DIR / f"{book_id}.mtime"


def render_cover(source_path: Path, dest_path: Path) -> bool:
    """Render a PDF's first page to a JPEG thumbnail at dest_path.

    Pure rendering, no book_id/cache-marker bookkeeping -- shared by
    cover_image() below (the filesystem catalog) and the DB-backed public
    resources catalog (app.routers.materials), which caches against its
    own LibraryResource row instead of a sidecar marker file. Returns
    False (not an exception) on any failure, same "fall back to a generic
    icon" contract cover_image() already has.
    """
    try:
        import pypdfium2 as pdfium
        document = pdfium.PdfDocument(str(source_path))
        try:
            image = document[0].render(scale=0.8).to_pil().convert("RGB")
        finally:
            document.close()
        image.thumbnail((420, 560))
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(dest_path, "JPEG", quality=78)
        return True
    except Exception:
        logger.exception(f"render_cover failed for {source_path}")
        return False


def cover_image(book_id: str) -> Path | None:
    """JPEG thumbnail of a catalog book's first page.

    None (not an error) when the book isn't a PDF, or when rendering it
    fails -- callers fall back to a generic icon rather than losing the
    whole listing over one bad file. An invalid/missing book_id still
    raises BookError, via the same _record() every other lookup here uses.
    """
    record, path = _record(book_id)
    if record["extension"] != "pdf":
        return None
    try:
        source_mtime = path.stat().st_mtime
    except OSError:
        return None
    image_path, marker_path = _cover_paths(book_id)
    try:
        if image_path.is_file() and float(marker_path.read_text()) == source_mtime:
            return image_path
    except (OSError, ValueError):
        pass
    if not render_cover(path, image_path):
        return None
    marker_path.write_text(repr(source_mtime))
    return image_path


def _extract_text_document(path: Path, raw: bytes) -> dict:
    text, _ = extract_source_text(path.name, raw)
    pages = [part.strip() for part in text.split("\f") if part.strip()]
    if not pages:
        pages = [text]
    expanded: list[str] = []
    for page in pages:
        if len(page) <= 16000:
            expanded.append(page)
        else:
            expanded.extend(page[index:index + 16000] for index in range(0, len(page), 16000))
    pages = expanded[:book_sources.MAX_PAGES]
    if not any(len(page) >= 20 for page in pages):
        raise book_sources.BookError("no_text")
    return {
        "title": _title(path),
        "page_count": len(pages),
        "pages": pages,
        "chapters": [],
        "ocr_pages": 0,
        "unreadable_pages": sum(len(page) < 20 for page in pages),
    }


def _cache_path(book_id: str) -> Path:
    return _EXTRACTION_CACHE_DIR / f"{book_id}.json"


def _load_cached_extraction(book_id: str, source_mtime: float) -> dict | None:
    cache_file = _cache_path(book_id)
    try:
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if cached.get("_source_mtime") != source_mtime:
        return None
    cached.pop("_source_mtime", None)
    return cached


def _store_cached_extraction(book_id: str, source_mtime: float, extracted: dict) -> None:
    try:
        _EXTRACTION_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        payload = {**extracted, "_source_mtime": source_mtime}
        _cache_path(book_id).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # Caching is an optimization; extraction already succeeded without it.


def _load_seed_extraction(book_id: str) -> dict | None:
    try:
        raw = (_SEED_CACHE_DIR / f"{book_id}.json").read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


# Refusals that depend only on the file and our limits, so asking again is
# pointless. Anything about OCR itself may pass next time and is not here.
_PERMANENT_REFUSALS = {"too_many_scanned_pages", "page_limit", "file_too_large", "encrypted_pdf"}


def _refusal_key(source_mtime: float) -> list:
    return [source_mtime, book_sources.MAX_LIBRARY_BYTES, book_sources.MAX_LIBRARY_PAGES,
            book_sources.MAX_LIBRARY_OCR_PAGES]


def _raise_known_refusal(book_id: str, source_mtime: float) -> None:
    try:
        known = json.loads((_EXTRACTION_CACHE_DIR / f"{book_id}.refused").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if known.get("key") == _refusal_key(source_mtime):
        raise book_sources.BookError(known["code"])


def _store_refusal(book_id: str, source_mtime: float, code: str) -> None:
    try:
        _EXTRACTION_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (_EXTRACTION_CACHE_DIR / f"{book_id}.refused").write_text(
            json.dumps({"key": _refusal_key(source_mtime), "code": code}), encoding="utf-8")
    except OSError:
        pass  # only an optimization, like the cache above


def extract(book_id: str) -> dict:
    _, path = _record(book_id)
    try:
        source_mtime = path.stat().st_mtime
    except OSError as exc:
        raise book_sources.BookError("not_found") from exc
    cached = _load_cached_extraction(book_id, source_mtime)
    if cached is not None:
        return cached
    seeded = _load_seed_extraction(book_id)
    if seeded is not None:
        _store_cached_extraction(book_id, source_mtime, seeded)
        return seeded
    _raise_known_refusal(book_id, source_mtime)
    try:
        return _extract_file(book_id, path, source_mtime)
    except book_sources.BookError as exc:
        if str(exc) in _PERMANENT_REFUSALS:
            _store_refusal(book_id, source_mtime, str(exc))
        raise


def _extract_file(book_id: str, path: Path, source_mtime: float) -> dict:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise book_sources.BookError("not_found") from exc
    if path.suffix.casefold() == ".pdf":
        extracted = book_sources.extract_pdf(
            raw,
            path.name,
            "application/pdf",
            max_bytes=book_sources.MAX_LIBRARY_BYTES,
            max_pages=book_sources.MAX_LIBRARY_PAGES,
            max_ocr_pages=book_sources.MAX_LIBRARY_OCR_PAGES,
        )
    else:
        extracted = _extract_text_document(path, raw)
    _store_cached_extraction(book_id, source_mtime, extracted)
    return extracted


async def warm_cache_in_background() -> None:
    """Extracts (OCR included) every resolvable book that isn't already
    cached, one at a time, in the background.

    The operator here only ever runs `git pull && docker compose up -d
    --build` -- there's no separate step to manually pre-warm a fully-scanned
    textbook's OCR cache before a teacher hits it live. Called fire-and-forget
    from the app's startup (not awaited there), so a slow first pass never
    delays startup or the healthcheck; already-cached books (the common case
    on every redeploy after the first, since the cache now lives in a
    persisted volume) cost one cheap stat() call each and finish in well
    under a second.
    """
    try:
        books = await asyncio.to_thread(resolvable_books)
    except Exception as exc:
        logger.warning(f"book cache warm-up: could not list resolvable books: {exc}")
        return
    ok, failed = 0, 0
    for record in books.values():
        try:
            await asyncio.to_thread(extract, record["id"])
            ok += 1
        except Exception as exc:
            failed += 1
            logger.warning(f"book cache warm-up: failed on {record['relative_path']}: {exc}")
    await asyncio.to_thread(release_memory)  # whole PDFs were in memory
    logger.info(f"book cache warm-up: done, {ok} ok, {failed} failed out of {len(books)}")
