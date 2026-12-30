""""Маводҳои ман" in the bot: the teacher's saved materials, with filters.

Shows everything in the teacher's library, made here or on the website, and
sends any of it again as a file. Downloading a saved material is free, as on
the site. Data comes from the backend's own library endpoints, signed in as
the teacher, so one teacher can never open another's material.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

from app.auth import create_access_token
from app.logger import get_logger
from app.telegram import service
from app.telegram import watcher_extras as wx
from app.telegram.material_maker import _FORMATS, _rows, SUBJECTS, TYPE_LABEL, TYPES, MaterialMaker

logger = get_logger(__name__)

CB = "ml:"
PAGE_SIZE = 8
FETCH_SIZE, FETCH_PAGES = 100, 10
LIST_TIMEOUT = 20
_DUSHANBE = timezone(timedelta(hours=5))
_SUBJECT_LABEL = dict(SUBJECTS)
_FORMAT_LABEL = {"docx": "📄 Word", "pdf": "📕 PDF", "pptx": "📊 PowerPoint"}

# type -> (endpoint of one item, field that holds the content)
_ITEM = {
    "konspekt": ("konspekts", "content"),
    "lektsiya": ("lectures", "content"),
    "test": ("tests", "questions_json"),
    "prezentatsiya": ("presentations", "slides_json"),
    "amaliy": ("practical-tasks", "tasks_json"),
}


@dataclass
class View:
    kind: str = ""
    grade: str = ""
    subject: str = ""
    page: int = 0
    # What the numbered filter buttons on the screen stand for.
    options: list[str] = field(default_factory=list)

    @property
    def filtered(self) -> bool:
        return bool(self.kind or self.grade or self.subject)

    def matches(self, row: dict, *, skip: str = "") -> bool:
        return all(
            name == skip or not wanted or (row.get(key) or "") == wanted
            for name, key, wanted in (
                ("kind", "type", self.kind), ("grade", "grade", self.grade), ("subject", "subject", self.subject))
        )


def _button(label: str, data: str) -> dict:
    return {"text": label, "callback_data": CB + data}


def _short(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[:limit - 1].rstrip() + "…"


def _grade_number(grade: str) -> int:
    digits = "".join(c for c in grade if c.isdigit())
    return int(digits) if digits else 99


def _grade_label(grade: str) -> str:
    digits = "".join(c for c in grade if c.isdigit())
    return f"Синфи {digits}" if digits else grade


def _icon(kind: str) -> str:
    return TYPE_LABEL[kind].split(" ", 1)[0]


class MaterialLibrary:
    def __init__(self, maker: MaterialMaker):
        self.maker = maker  # shares its Telegram client, HTTP client and file sending
        self._views: dict[int, View] = {}
        self._tasks: dict[int, asyncio.Task] = {}

    @property
    def client(self):
        return self.maker.client

    async def aclose(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()

    def _start(self, chat_id: int, work) -> None:
        """Beside the bot's own loop: a slow backend must not hold up other
        teachers or a payment. One at a time per chat, so impatient taps do
        not send the same file five times."""
        running = self._tasks.get(chat_id)
        if running is not None and not running.done():
            work.close()
            return

        async def guarded() -> None:
            try:
                await work
            except Exception as e:
                logger.error(f"[material_library] chat {chat_id}: {type(e).__name__}: {e}")
                await self.client.send_message(
                    chat_id, "⚠️ Ҳозир нашуд. Каме дертар аз нав кӯшиш кунед ё маводро дар сомона кушоед: "
                    f"{wx.SITE_URL}/dashboard/lessons")

        self._tasks[chat_id] = asyncio.create_task(guarded())

    async def open(self, chat_id: int) -> None:
        if await service.account_for_chat(chat_id) is None:
            await self.maker.bot._start_link(
                chat_id, intro="Барои дидани маводҳоятон ба ҳисоби Rahnamo ворид шавед (як маротиба).\n\n",
                then_library=True,
            )
            return
        self._views[chat_id] = View()
        self._start(chat_id, self._list(chat_id, None))

    async def handle_callback(self, chat_id: int, callback_id: str | None, data: str,
                              message_id: int | None) -> None:
        await self.maker._answer(callback_id)
        action, _, value = data.removeprefix(CB).partition(":")
        view = self._views.setdefault(chat_id, View())

        if action == "get":
            kind, _, rest = value.partition(":")
            item_id, _, fmt = rest.partition(":")
            if kind in _ITEM and fmt in _FORMATS.get(kind, ("docx", "pdf")):
                self._start(chat_id, self._send(chat_id, kind, item_id, fmt))
            return
        if action == "open":
            kind, _, item_id = value.partition(":")
            if kind in _ITEM:
                self._start(chat_id, self._card(chat_id, message_id, kind, item_id))
            return
        if action == "by" and value in ("kind", "grade", "subject"):
            self._start(chat_id, self._choices(chat_id, message_id, value))
            return

        if action == "page" and value.isdigit():
            view.page = int(value)
        elif action == "reset":
            view = self._views[chat_id] = View()
        elif action == "set":
            name, _, index = value.partition(":")
            if name not in ("kind", "grade", "subject"):
                return
            if index == "all":
                setattr(view, name, "")
            elif index.isdigit() and int(index) < len(view.options):
                setattr(view, name, view.options[int(index)])
            view.page = 0
        elif action != "list":
            return
        self._start(chat_id, self._list(chat_id, message_id))

    # -- backend -----------------------------------------------------------

    async def _headers(self, chat_id: int) -> dict | None:
        account = await service.account_for_chat(chat_id)
        if account is None:
            await self.client.send_message(
                chat_id, f"Шумо аз ҳисоб баромадаед. «{wx.T_MATERIALS}»-ро пахш карда, аз нав ворид шавед.")
            return None
        return {"Authorization": f"Bearer {create_access_token(account.user_id)}"}

    async def _rows(self, headers: dict) -> list[dict]:
        """Every saved material, newest first (titles only, no content)."""
        found: list[dict] = []
        for page in range(1, FETCH_PAGES + 1):
            r = await self.maker.http.get(
                "/api/materials/library", headers=headers, timeout=LIST_TIMEOUT,
                params={"page": page, "page_size": FETCH_SIZE})
            r.raise_for_status()
            batch = r.json()
            found += [row for row in batch if row.get("type") in _ITEM]
            # The page size counts per material type, so fewer rows than
            # one page means no type has more.
            if len(batch) < FETCH_SIZE:
                break
        found.sort(key=lambda row: row.get("created_at") or "", reverse=True)
        return found

    async def _item(self, headers: dict, kind: str, item_id: str) -> tuple[dict, dict] | None:
        path, content_field = _ITEM[kind]
        r = await self.maker.http.get(f"/api/materials/{path}/{item_id}", headers=headers, timeout=LIST_TIMEOUT)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        item = r.json()
        content = json.loads(item.get(content_field) or "{}")
        content["title"] = item.get("title") or content.get("title") or ""
        return item, content

    # -- screens -----------------------------------------------------------

    async def _show(self, chat_id: int, message_id: int | None, text: str, rows: list[list[dict]]) -> None:
        markup = {"inline_keyboard": rows}
        if not await self.maker._edit(chat_id, message_id, text, markup):
            await self.client.send_message(chat_id, text, reply_markup=markup)

    async def _list(self, chat_id: int, message_id: int | None) -> None:
        headers = await self._headers(chat_id)
        if headers is None:
            return
        view = self._views.setdefault(chat_id, View())
        everything = await self._rows(headers)
        if not everything:
            await self._show(chat_id, message_id, "📂 Шумо ҳоло ягон мавод надоред.",
                             [[{"text": wx.T_CREATE, "callback_data": "mk:new"}]])
            return

        rows = [row for row in everything if view.matches(row)]
        pages = max(1, -(-len(rows) // PAGE_SIZE))
        view.page = min(view.page, pages - 1)
        text = f"📂 Маводҳои ман: {len(everything)}"
        if view.filtered:
            text += f"\n🔎 Мувофиқи филтр: {len(rows)}"
        text += "\n\nБарои гирифтани файл маводро пахш кунед." if rows else "\n\nБо ин филтр мавод нест."

        keyboard = [
            [_button(_short(f"{_icon(row['type'])} {row['title']}", 44)
                     + (f" · {_grade_number(row['grade'])}" if _grade_number(row["grade"]) != 99 else ""),
                     f"open:{row['type']}:{row['id']}")]
            for row in rows[view.page * PAGE_SIZE:(view.page + 1) * PAGE_SIZE]
        ]
        if pages > 1:
            keyboard.append([
                _button("◀️", f"page:{(view.page - 1) % pages}"),
                _button(f"{view.page + 1} / {pages}", "list"),
                _button("▶️", f"page:{(view.page + 1) % pages}"),
            ])
        keyboard.append([
            _button(f"✔️ {TYPE_LABEL[view.kind].split(' ', 1)[1]}" if view.kind else "🔎 Навъ", "by:kind"),
            _button(f"✔️ {_grade_label(view.grade)}" if view.grade else "🎓 Синф", "by:grade"),
        ])
        keyboard.append([_button(
            f"✔️ {_SUBJECT_LABEL.get(view.subject, view.subject)}" if view.subject else "📚 Фан", "by:subject")])
        if view.filtered:
            keyboard.append([_button("✖️ Тоза кардани филтр", "reset")])
        await self._show(chat_id, message_id, text, keyboard)

    async def _choices(self, chat_id: int, message_id: int | None, name: str) -> None:
        """Only values the teacher really has, each with its count, so a
        choice never leads to an empty list."""
        headers = await self._headers(chat_id)
        if headers is None:
            return
        view = self._views.setdefault(chat_id, View())
        key = "type" if name == "kind" else name
        counts: dict[str, int] = {}
        for row in await self._rows(headers):
            if row.get(key) and view.matches(row, skip=name):
                counts[row[key]] = counts.get(row[key], 0) + 1

        if name == "kind":
            title, per_row = "Кадом навъи мавод?", 1
            view.options = [k for k, _ in TYPES if k in counts]
            labels = [TYPE_LABEL[k] for k in view.options]
        elif name == "grade":
            title, per_row = "Кадом синф?", 3
            view.options = sorted(counts, key=lambda g: (_grade_number(g), g))
            labels = [_grade_label(g) for g in view.options]
        else:
            title, per_row = "Кадом фан?", 2
            view.options = sorted(counts, key=lambda s: _SUBJECT_LABEL.get(s, s))
            labels = [_SUBJECT_LABEL.get(s, s) for s in view.options]

        buttons = [_button(f"{_short(label, 30)} ({counts[value]})", f"set:{name}:{i}")
                   for i, (label, value) in enumerate(zip(labels, view.options))][:60]
        await self._show(chat_id, message_id, f"🔎 {title}", [
            *_rows(buttons, per_row), [_button("Ҳама", f"set:{name}:all"), _button("⬅️ Бозгашт", "list")]])

    async def _card(self, chat_id: int, message_id: int | None, kind: str, item_id: str) -> None:
        headers = await self._headers(chat_id)
        if headers is None:
            return
        found = await self._item(headers, kind, item_id)
        if found is None:
            await self._show(chat_id, message_id, "Ин мавод ёфт нашуд. Шояд он нест карда шудааст.",
                             [[_button("⬅️ Рӯйхат", "list")]])
            return
        item, _ = found
        lines = [f"{TYPE_LABEL[kind]}", f"Мавзӯъ: {item['title']}"]
        if item.get("subject"):
            lines.append(f"Фан: {_SUBJECT_LABEL.get(item['subject'], item['subject'])}")
        if item.get("grade"):
            lines.append(_grade_label(item["grade"]))
        try:
            made = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00"))
            lines.append(f"Сана: {made.astimezone(_DUSHANBE):%d.%m.%Y %H:%M}")
        except (KeyError, ValueError, AttributeError):
            pass
        lines.append("\nФайлро аз нав гирифтан ройгон аст.")
        await self._show(chat_id, message_id, "\n".join(lines), [
            [_button(_FORMAT_LABEL[fmt], f"get:{kind}:{item_id}:{fmt}") for fmt in _FORMATS.get(kind, ("docx", "pdf"))],
            [{"text": "🌐 Дар сомона дидан", "url": f"{wx.SITE_URL}/dashboard/materials/{kind}/{item_id}"}],
            [_button("⬅️ Рӯйхат", "list")],
        ])

    async def _send(self, chat_id: int, kind: str, item_id: str, fmt: str) -> None:
        headers = await self._headers(chat_id)
        if headers is None:
            return
        try:
            await self.client.call("sendChatAction", {"chat_id": chat_id, "action": "upload_document"})
        except Exception:
            pass  # only the "sending a file" hint
        found = await self._item(headers, kind, item_id)
        if found is None:
            await self.client.send_message(chat_id, "Ин мавод ёфт нашуд. Шояд он нест карда шудааст.")
            return
        item, content = found
        language = content.get("language") if isinstance(content.get("language"), str) else "Русский"
        await self.maker.send_file(chat_id, headers, kind, fmt, content, item["title"], language)
