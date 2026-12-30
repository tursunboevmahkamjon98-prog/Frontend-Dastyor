"""Create a lesson material inside the @Rahnamorahnamobot chat.

The teacher taps type, class, subject and language, types the topic, and
gets the finished Word / PDF / PowerPoint files back in the chat.

The generation itself is NOT done here. This process asks the backend over
HTTP, signed in as that teacher, through the same endpoints the website
uses. So the price, the refund when something fails, the hourly quota, the
AI queue, the school-book lookup and the teacher's library on the site are
all the website's own, and cannot drift apart from it.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field

import httpx

from app.auth import create_access_token
from app.limits import GENERATION_PRICE_DIRAMS
from app.logger import get_logger
from app.telegram import service
from app.telegram import watcher_extras as wx
from app.telegram.config import get_telegram_settings

logger = get_logger(__name__)

CB = "mk:"  # every callback of this flow starts with it

TYPES: list[tuple[str, str]] = [
    ("konspekt", "📘 Конспект"),
    ("lektsiya", "💡 Лексия"),
    ("test", "✅ Тест"),
    ("prezentatsiya", "📊 Презентатсия"),
    ("amaliy", "📝 Супоришҳои амалӣ"),
]
TYPE_LABEL = dict(TYPES)
ALL = "all"

# (what the backend expects, what the teacher sees). The first value must
# stay exactly as in the website's SUBJECTS list (src/lib/material-types.ts):
# the backend picks subject-specific prompts and the school book by it.
SUBJECTS: list[tuple[str, str]] = [
    ("Математика", "Математика"),
    ("Алгебра", "Алгебра"),
    ("Геометрия", "Геометрия"),
    ("Информатика", "Информатика"),
    ("Физика", "Физика"),
    ("Химия", "Химия"),
    ("Биология", "Биология"),
    ("География", "География"),
    ("Таджикский язык", "Забони тоҷикӣ"),
    ("Таджикская литература", "Адабиёт"),
    ("Русский язык", "Забони русӣ"),
    ("Английский язык", "Забони англисӣ"),
    ("История Таджикистана", "Таърихи Тоҷикистон"),
    ("Всемирная история", "Таърихи ҷаҳон"),
    ("Забони арабӣ", "Забони арабӣ"),
    ("Забони фаронсавӣ", "Забони фаронсавӣ"),
    ("Забони немисӣ", "Забони немисӣ"),
    ("Санъат", "Санъат"),
    ("Суруд ва мусиқӣ", "Суруд ва мусиқӣ"),
    ("Технология", "Технология"),
    ("Интихоби касб", "Интихоби касб"),
    ("Маърифати оиладорӣ", "Маърифати оиладорӣ"),
    ("Омодагии ибтидоии ҳарбӣ", "Омодагии ҳарбӣ"),
    ("Ҳуқуқ", "Ҳуқуқ"),
    ("Табиатшиносӣ", "Табиатшиносӣ"),
    ("Тарбияи ҷисмонӣ", "Тарбияи ҷисмонӣ"),
    ("Ҷомеашиносӣ", "Ҷомеашиносӣ"),
    ("Соати тарбиявӣ", "Соати тарбиявӣ"),
    ("Синфҳои ибтидоӣ", "Синфҳои ибтидоӣ"),
]
LANGUAGES: list[tuple[str, str]] = [
    ("Таджикский", "🇹🇯 Тоҷикӣ"),
    ("Русский", "🇷🇺 Русӣ"),
    ("Английский", "🇬🇧 Англисӣ"),
]

TOPIC_MIN, TOPIC_MAX = 3, 200
BOOK_TIMEOUT = 240        # opening a scanned book for the first time is slow
GENERATE_TIMEOUT = 25 * 60
PROGRESS_SECONDS = 15
# A busy AI puts the order in the backend's queue, which gives up after 24 hours.
ORDER_POLL_SECONDS = 15
ORDER_TIMEOUT = 25 * 3600
JOBS_STATE_KEY = "sms_watcher:create_jobs"

# What the website sends when the teacher leaves its lesson-design panel alone.
_TEACHER_CONTEXT = "\n".join([
    "Lesson goal: explain",
    "Student familiarity: some",
    "Lesson design framework: Gagné's Nine Events",
    "Framework stages: Gain attention -> Inform learners of objectives -> Stimulate recall -> "
    "Present the content -> Provide guidance -> Elicit performance -> Provide feedback -> "
    "Assess performance -> Enhance retention and transfer",
    "Framework guidance: Use the nine events in order. Give meaningful time to practice and "
    "feedback; do not let explanation take the whole lesson.",
    "Session duration: 45 minutes",
    "Delivery mode: Face-to-face",
])

# File formats per material: Word to edit and PDF to print; a deck is .pptx.
_FORMATS = {"prezentatsiya": ("pptx",)}
_MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
}


@dataclass
class Draft:
    stage: str = "type"  # type, grade, subject, language, topic, confirm
    kind: str = ""
    grade: int = 0
    subject: int = -1
    language: int = -1
    topic: str = ""
    message_id: int | None = None

    @property
    def types(self) -> list[str]:
        return [t for t, _ in TYPES] if self.kind == ALL else [self.kind]

    @property
    def price(self) -> int:
        return len(self.types) * GENERATION_PRICE_DIRAMS

    @property
    def kind_label(self) -> str:
        return f"📦 Ҳамаи {len(TYPES)} мавод" if self.kind == ALL else TYPE_LABEL[self.kind]

    def summary(self) -> str:
        """Only the answers given so far."""
        lines = [self.kind_label] if self.kind else []
        if self.grade:
            lines.append(f"Синф: {self.grade}")
        if self.subject >= 0:
            lines.append(f"Фан: {SUBJECTS[self.subject][1]}")
        if self.language >= 0:
            lines.append(f"Забон: {LANGUAGES[self.language][1]}")
        if self.topic:
            lines.append(f"Мавзӯъ: {self.topic}")
        return "\n".join(lines)


@dataclass
class Outcome:
    content: dict = field(default_factory=dict)
    ids: dict = field(default_factory=dict)


class MakeError(Exception):
    """Carries the Tajik text the teacher should read."""


def money(dirams: int) -> str:
    return wx._somoni(dirams)  # "1 сомонӣ", not "1,00 сомонӣ"


def _rows(buttons: list[dict], per_row: int) -> list[list[dict]]:
    return [buttons[i:i + per_row] for i in range(0, len(buttons), per_row)]


def _button(label: str, data: str) -> dict:
    return {"text": label, "callback_data": CB + data}


CANCEL_ROW = [_button("❌ Бекор", "cancel")]


class MaterialMaker:
    """One per bot. ``bot`` supplies the Telegram client, the login step and
    the top-up step this flow hands over to."""

    def __init__(self, bot, *, http: httpx.AsyncClient | None = None):
        self.bot = bot
        self._http = http
        self._drafts: dict[int, Draft] = {}
        self._last: dict[int, Draft] = {}       # for "another topic"
        self._jobs: dict[int, asyncio.Task] = {}

    @property
    def client(self):
        return self.bot.client

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(
                base_url=get_telegram_settings().TELEGRAM_BACKEND_URL.rstrip("/"),
                timeout=httpx.Timeout(120, connect=15),
            )
        return self._http

    async def aclose(self) -> None:
        for task in list(self._jobs.values()):
            task.cancel()
        if self._http is not None:
            await self._http.aclose()

    # -- conversation ------------------------------------------------------

    def forget(self, chat_id: int) -> None:
        """Drop unfinished answers. A generation already running goes on."""
        self._drafts.pop(chat_id, None)

    def wants_text(self, chat_id: int) -> bool:
        draft = self._drafts.get(chat_id)
        return draft is not None and draft.stage == "topic"

    async def start(self, chat_id: int) -> None:
        self.forget(chat_id)
        if chat_id in self._jobs:
            await self.client.send_message(
                chat_id, "⏳ Маводи пешинаатон ҳоло сохта мешавад. Баъд аз тайёр шуданаш навашро оғоз кунед.",
            )
            return
        if await service.account_for_chat(chat_id) is None:
            await self.bot._start_link(
                chat_id, intro="Барои сохтани мавод ба ҳисоби Rahnamo ворид шавед (як маротиба).\n\n",
                then_create=True,
            )
            return
        self._drafts[chat_id] = Draft()
        await self._ask(chat_id)

    async def _ask(self, chat_id: int) -> None:
        """Show the question of the current step, in the same message."""
        draft = self._drafts[chat_id]
        done = draft.summary()
        head = f"{done}\n\n" if done else ""
        if draft.stage == "type":
            text = f"✨ Чӣ созем?\nҲар як мавод — {money(GENERATION_PRICE_DIRAMS)}."
            rows = _rows([_button(label, f"t:{key}") for key, label in TYPES], 2)
            rows.append([_button(
                f"📦 Ҳамаи {len(TYPES)} мавод — {money(len(TYPES) * GENERATION_PRICE_DIRAMS)}", f"t:{ALL}")])
        elif draft.stage == "grade":
            text = head + "Барои кадом синф?"
            rows = _rows([_button(str(n), f"g:{n}") for n in range(1, 12)], 4)
        elif draft.stage == "subject":
            text = head + "Кадом фан?"
            rows = _rows([_button(label, f"s:{i}") for i, (_, label) in enumerate(SUBJECTS)], 2)
        elif draft.stage == "language":
            text = head + "Мавод бо кадом забон бошад?"
            rows = [[_button(label, f"l:{i}") for i, (_, label) in enumerate(LANGUAGES)]]
        elif draft.stage == "topic":
            text = head + "✏️ Акнун мавзӯи дарсро нависед.\nМасалан: Фотосинтез"
            rows = []
        else:
            account = await service.account_for_chat(chat_id)
            balance = await service.current_balance_dirams(account.user_id) if account else 0
            text = f"{head}Нарх: {money(draft.price)}\nБаланси шумо: {money(balance)}"
            if balance < draft.price:
                text += "\n\n⚠️ Баланс кифоя нест. Аввал балансро пур кунед."
                rows = [[_button("💰 Пур кардани баланс", "topup")]]
            else:
                rows = [[_button("✅ Созед", "go")], [_button("✏️ Мавзӯи дигар", "topic")]]
        await self._show(chat_id, draft, text, {"inline_keyboard": [*rows, CANCEL_ROW]})

    async def _show(self, chat_id: int, draft: Draft, text: str, markup: dict | None) -> None:
        if draft.message_id and await self._edit(chat_id, draft.message_id, text, markup):
            return
        sent = await self.client.send_message(chat_id, text, reply_markup=markup)
        draft.message_id = (sent or {}).get("message_id")

    async def _edit(self, chat_id: int, message_id: int | None, text: str, markup: dict | None = None) -> bool:
        if not message_id:
            return False
        try:
            await self.client.call("editMessageText", {
                "chat_id": chat_id, "message_id": message_id, "text": text, "reply_markup": markup,
            })
            return True
        except Exception as e:
            if "not modified" in str(e).lower():
                return True
            logger.warning(f"[material_maker] could not edit message: {e}")
            return False

    async def handle_topic(self, chat_id: int, message: dict) -> None:
        body = " ".join((message.get("text") or "").split())
        if body.lower() in ("/cancel", "бекор", "cancel"):
            self.forget(chat_id)
            await self.bot._teacher_menu(chat_id, "Бекор карда шуд.")
            return
        if len(body) < TOPIC_MIN:
            await self.client.send_message(chat_id, "Мавзӯи дарсро бо матн нависед. Масалан: Фотосинтез")
            return
        if len(body) > TOPIC_MAX:
            await self.client.send_message(
                chat_id, f"Мавзӯъ хеле дароз аст. Онро кӯтоҳтар нависед (то {TOPIC_MAX} аломат).")
            return
        draft = self._drafts[chat_id]
        draft.topic = body
        draft.stage = "confirm"
        draft.message_id = None  # the teacher just wrote: continue below that
        await self._ask(chat_id)

    async def handle_callback(self, chat_id: int, callback_id: str | None, data: str,
                              message_id: int | None) -> None:
        action, _, value = data.removeprefix(CB).partition(":")
        await self._answer(callback_id)

        if action == "new":
            await self.start(chat_id)
            return
        if action == "again":
            last = self._last.get(chat_id)
            if last is None or chat_id in self._jobs or await service.account_for_chat(chat_id) is None:
                await self.start(chat_id)
                return
            self._drafts[chat_id] = Draft(
                stage="topic", kind=last.kind, grade=last.grade, subject=last.subject, language=last.language)
            await self._ask(chat_id)
            return
        if action == "topup":
            self.forget(chat_id)
            await self.bot._start_self_topup(chat_id)
            return

        draft = self._drafts.get(chat_id)
        if draft is None or draft.message_id != message_id:
            if chat_id not in self._jobs:  # a second tap on "make it" is no news
                await self.client.send_message(
                    chat_id, f"Ин тугма кӯҳна шудааст. Барои оғоз «{wx.T_CREATE}»-ро пахш кунед.")
            return

        if action == "cancel":
            self.forget(chat_id)
            await self._edit(chat_id, message_id, "Бекор карда шуд.")
            return
        if action == "go":
            if draft.stage == "confirm":
                # No await between taking the draft and registering the job,
                # so a double tap cannot start (and pay for) two.
                self.forget(chat_id)
                self._launch(chat_id, draft)
            return
        if action == "topic" and draft.stage == "confirm":
            draft.topic, draft.stage = "", "topic"
        elif action == "t" and draft.stage == "type" and (value == ALL or value in TYPE_LABEL):
            draft.kind, draft.stage = value, "grade"
        elif action in ("g", "s", "l") and value.isdigit():
            number = int(value)
            if action == "g" and draft.stage == "grade" and 1 <= number <= 11:
                draft.grade, draft.stage = number, "subject"
            elif action == "s" and draft.stage == "subject" and number < len(SUBJECTS):
                draft.subject, draft.stage = number, "language"
            elif action == "l" and draft.stage == "language" and number < len(LANGUAGES):
                draft.language, draft.stage = number, "topic"
            else:
                return
        else:
            return
        await self._ask(chat_id)

    async def _answer(self, callback_id: str | None) -> None:
        """Stops the button's spinner. Telegram refuses this for old taps,
        which must not stop the tap itself from working."""
        try:
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
        except Exception as e:
            logger.warning(f"[material_maker] answerCallbackQuery: {e}")

    # -- generation --------------------------------------------------------

    def _launch(self, chat_id: int, draft: Draft) -> None:
        if chat_id in self._jobs:
            return
        task = asyncio.create_task(self._run(chat_id, draft))
        self._jobs[chat_id] = task
        task.add_done_callback(lambda _: self._jobs.pop(chat_id, None))

    async def _run(self, chat_id: int, draft: Draft) -> None:
        stage = {"text": "📚 Китоби дарсиро меёбам…"}
        await self._remember_jobs()
        ticker = asyncio.create_task(self._tick(chat_id, draft, stage))
        try:
            account = await service.account_for_chat(chat_id)
            if account is None:  # logged out in between
                raise MakeError("Шумо аз ҳисоб баромадаед. Аз нав ворид шавед.")
            headers = {"Authorization": f"Bearer {create_access_token(account.user_id)}"}
            book = await self._find_book(headers, draft)
            stage["text"] = "✍️ AI маводро менависад…"
            outcome = await self._generate(headers, draft, book, stage)
            self._last[chat_id] = draft
            stage["text"] = "📄 Файлҳоро омода мекунам…"
            unsent = await self._send_files(chat_id, headers, draft, outcome)
            await self._stop(ticker)
            await self._edit(chat_id, draft.message_id, f"✅ Тайёр!\n\n{draft.summary()}")
            await self._send_result(chat_id, draft, outcome, book, unsent, account.user_id)
        except MakeError as e:
            await self._stop(ticker)
            await self._edit(chat_id, draft.message_id, f"⚠️ Сохта нашуд.\n\n{draft.summary()}")
            await self.client.send_message(chat_id, str(e), reply_markup={"inline_keyboard": [
                [_button("🔄 Аз нав кӯшиш кардан", "new")]]})
        except Exception as e:
            await self._stop(ticker)
            logger.error(f"[material_maker] chat {chat_id}: {type(e).__name__}: {e}", exc_info=True)
            await self.client.send_message(
                chat_id,
                "⚠️ Хатогии техникӣ. Агар мавод сохта нашуда бошад, пул ба балансатон бармегардад. "
                f"Агар тайёр шуда бошад, он дар сомона аст: {wx.SITE_URL}/dashboard/lessons",
            )
        except asyncio.CancelledError:
            # The bot is stopping. The stored job list stays as it is, so the
            # next start tells this teacher what happened.
            ticker.cancel()
            raise
        await self._remember_jobs(without=chat_id)

    @staticmethod
    async def _stop(ticker: asyncio.Task) -> None:
        """Waited for, so a late clock edit cannot overwrite the result."""
        ticker.cancel()
        await asyncio.gather(ticker, return_exceptions=True)

    async def _tick(self, chat_id: int, draft: Draft, stage: dict) -> None:
        started = time.monotonic()
        while True:
            minutes, seconds = divmod(int(time.monotonic() - started), 60)
            await self._edit(
                chat_id, draft.message_id,
                f"{draft.summary()}\n\n{stage['text']}\n⏱ {minutes}:{seconds:02d}\n\n"
                "Одатан чанд дақиқа мегирад. Чатро бастан мумкин аст — файлҳо худашон меоянд.",
            )
            try:
                await self.client.call("sendChatAction", {"chat_id": chat_id, "action": "upload_document"})
            except Exception:
                pass  # only the "sending a file" hint under the bot's name
            await asyncio.sleep(stage.get("pause", PROGRESS_SECONDS))

    async def _find_book(self, headers: dict, draft: Draft) -> dict | None:
        """The school book for this class and subject, or None: a subject
        without a book is still made, just without one."""
        try:
            r = await self.http.get(
                "/api/materials/book-library/auto", headers=headers, timeout=BOOK_TIMEOUT,
                params={"subject": SUBJECTS[draft.subject][0], "grade": f"{draft.grade} класс"},
            )
            if r.status_code == 200:
                data = r.json()
                return {"source_id": data["source"]["id"], "title": data["book"]["title"]}
            logger.info(f"[material_maker] no book: HTTP {r.status_code}")
        except (httpx.HTTPError, ValueError, KeyError) as e:
            logger.warning(f"[material_maker] book lookup failed: {type(e).__name__}: {e}")
        return None

    async def _generate(self, headers: dict, draft: Draft, book: dict | None, stage: dict) -> Outcome:
        body = {
            "topic": draft.topic, "subject": SUBJECTS[draft.subject][0],
            "language": LANGUAGES[draft.language][0], "level": "Средний",
            "grade": f"{draft.grade} класс", "slide_count": 10, "question_count": 10,
            "test_type": "mixed", "include_examples": True, "types": draft.types,
            "teacher_context": _TEACHER_CONTEXT,
        }
        path = "/api/materials/generate-all-stream"
        if book:
            path = "/api/materials/generate-from-book-stream"
            body.update(source_id=book["source_id"], scope="all")
            body["teacher_context"] += f"\nSelected book: {book['title']}"

        order_id = None
        try:
            async with asyncio.timeout(GENERATE_TIMEOUT):
                async with self.http.stream("POST", path, headers=headers, json=body) as r:
                    if r.status_code != 200:
                        await r.aread()
                        logger.warning(f"[material_maker] {path}: HTTP {r.status_code} {r.text[:200]}")
                        raise MakeError(self._refusal(r.status_code))
                    async for line in r.aiter_lines():
                        if not line.startswith("data: "):
                            continue  # keep-alive padding
                        event = json.loads(line[6:])
                        if event.get("type") == "error":
                            logger.warning(f"[material_maker] generation refused: {event}")
                            raise MakeError(self._refusal(event.get("status")))
                        if event.get("type") == "complete":
                            outcome = Outcome(content=event.get("content") or {}, ids=event.get("ids") or {})
                            if event.get("order_id"):
                                order_id = event["order_id"]
                                break
                            if not outcome.ids:
                                raise MakeError(self._refusal(None))
                            return outcome
        except (httpx.HTTPError, TimeoutError, ValueError) as e:
            logger.error(f"[material_maker] stream broke: {type(e).__name__}: {e}")
        if order_id:
            stage.update(text="🕒 Ҳоло дархостҳо зиёданд. Маводи шумо дар навбат аст, худаш тайёр мешавад.",
                         pause=60)
            return await self._wait_for_order(headers, order_id, outcome)
        raise MakeError(
            "Алоқа бо сервер канда шуд. Агар мавод сохта нашуда бошад, пул ба балансатон бармегардад. "
            f"Агар тайёр шуда бошад, он дар сомона аст: {wx.SITE_URL}/dashboard/lessons"
        )

    async def _wait_for_order(self, headers: dict, order_id: str, outcome: Outcome) -> Outcome:
        """The materials are paid and wait in the backend's queue; `outcome`
        holds the ones that were made before."""
        until = time.monotonic() + ORDER_TIMEOUT
        while time.monotonic() < until:
            await asyncio.sleep(ORDER_POLL_SECONDS)
            try:
                r = await self.http.get(f"/api/materials/generation-orders/{order_id}", headers=headers)
                r.raise_for_status()
                order = r.json()
            except (httpx.HTTPError, ValueError) as e:
                logger.warning(f"[material_maker] order {order_id}: {type(e).__name__}: {e}")
                continue
            if order["status"] == "done":
                outcome.ids.update(order["ids"])
                outcome.content.update(order["content"])
                break
        if not outcome.ids:
            raise MakeError(self._refusal(None))
        return outcome

    @staticmethod
    def _refusal(status: int | None) -> str:
        if status == 402:
            return f"Баланс кифоя нест. Тугмаи «{wx.T_TOPUP}»-ро пахш кунед ва баъд аз нав кӯшиш кунед."
        if status == 429:
            return "Дар як соат мавод бисёр сохта шуд. Каме дертар аз нав кӯшиш кунед. Пул гирифта нашуд."
        return ("Ҳозир мавод сохта нашуд: AI банд аст ё хатогӣ рух дод. Барои ин пул гирифта намешавад. "
                "Баъд аз чанд дақиқа аз нав кӯшиш кунед.")

    # -- delivery ----------------------------------------------------------

    async def _send_files(self, chat_id: int, headers: dict, draft: Draft, outcome: Outcome) -> list[str]:
        """Sends every file; returns the labels of those that did not go."""
        unsent: list[str] = []
        for kind in draft.types:
            if kind not in outcome.ids:
                continue
            for fmt in _FORMATS.get(kind, ("docx", "pdf")):
                try:
                    await self.send_file(chat_id, headers, kind, fmt, outcome.content.get(kind) or {},
                                         draft.topic, LANGUAGES[draft.language][0])
                except Exception as e:
                    logger.error(f"[material_maker] {kind}.{fmt} not sent: {type(e).__name__}: {e}")
                    unsent.append(f"{TYPE_LABEL[kind]} ({fmt.upper()})")
        return unsent

    async def send_file(self, chat_id: int, headers: dict, kind: str, fmt: str, content: dict,
                        topic: str, language: str) -> None:
        r = await self.http.post(f"/api/materials/download-{fmt}", headers=headers, json={
            "material_type": kind, "content": content, "language": language,
        })
        r.raise_for_status()
        label = TYPE_LABEL[kind].split(" ", 1)[1]
        safe = "".join(c if c.isalnum() or c in " -" else " " for c in f"{label} - {topic}")
        name = " ".join(safe.split())[:80].strip()
        await self.client.call(
            "sendDocument",
            {"chat_id": chat_id, "caption": f"{TYPE_LABEL[kind]} · {topic}"},
            files={"document": (f"{name}.{fmt}", r.content, _MIME[fmt])},
        )

    async def _send_result(self, chat_id: int, draft: Draft, outcome: Outcome, book: dict | None,
                           unsent: list[str], user_id: str) -> None:
        lines = []
        if book:
            lines.append(f"📚 Аз рӯйи китоби: {book['title']}")
        failed = [TYPE_LABEL[k] for k in draft.types if k not in outcome.ids]
        if failed:
            lines.append(f"⚠️ Сохта нашуд: {', '.join(failed)}. Пулаш ба баланс баргашт.")
        if unsent:
            lines.append(f"⚠️ Ин файл фиристода нашуд: {', '.join(unsent)}. Онро аз сомона боргирӣ кунед.")
        balance = await service.current_balance_dirams(user_id)
        lines.append(f"💳 Баланс: {money(balance)}")
        lines.append("Маводро пеш аз дарс як бор хонда бароед. Он дар сомона ҳам нигоҳ дошта шуд.")

        kind, item_id = next(iter(outcome.ids.items()))
        url = (f"{wx.SITE_URL}/dashboard/materials/{kind}/{item_id}" if len(outcome.ids) == 1
               else f"{wx.SITE_URL}/dashboard/lessons")
        rows = [[_button("🔁 Мавзӯи дигар", "again"), _button("✨ Маводи нав", "new")],
                [{"text": "🌐 Дар сомона дидан", "url": url}]]
        if balance < GENERATION_PRICE_DIRAMS:
            rows.insert(0, [_button("💰 Пур кардани баланс", "topup")])
        await self.client.send_message(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": rows})

    # -- a restart in the middle -------------------------------------------

    async def _remember_jobs(self, without: int | None = None) -> None:
        try:
            await service.set_state(JOBS_STATE_KEY, json.dumps([c for c in self._jobs if c != without]))
        except Exception as e:
            logger.warning(f"[material_maker] could not store running jobs: {e}")

    async def report_interrupted(self) -> None:
        """After a restart (every deploy is one): tell the teachers whose
        material was being made, instead of leaving them with a clock that
        stopped. The backend gives the money back by itself when the
        connection drops before the material is saved."""
        try:
            chats = json.loads(await service.get_state(JOBS_STATE_KEY) or "[]")
            await service.set_state(JOBS_STATE_KEY, "[]")
        except Exception as e:
            logger.warning(f"[material_maker] could not read interrupted jobs: {e}")
            return
        for chat_id in chats:
            try:
                await self.client.send_message(
                    chat_id,
                    "⚠️ Бот аз нав оғоз шуд ва сохтани маводатон қатъ гардид. Агар мавод сохта нашуда бошад, "
                    "пул ба балансатон бармегардад. Агар тайёр шуда ё дар навбат бошад, он дар сомона пайдо мешавад.",
                    reply_markup={"inline_keyboard": [
                        [_button("✨ Аз нав сохтан", "new")],
                        [{"text": "🌐 Маводҳои ман", "url": f"{wx.SITE_URL}/dashboard/lessons"}]]},
                )
            except Exception as e:
                logger.warning(f"[material_maker] could not notify chat {chat_id}: {e}")
