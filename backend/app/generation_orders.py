"""Paid materials that could not be made at once.

When the AI is busy, its limit is reached or its credit is used up, a teacher
gets no error: the materials stay paid and wait here. A loop in the backend
makes them as soon as the AI answers again and tells the teacher in the bell.
Only after MAX_AGE, or when the AI cannot write that topic at all, the money
goes back. The orders are rows in the database, so a restart loses nothing.
"""
import asyncio
import json
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import ai_service, limits
from app.database import async_session
from app.i18n import get_message
from app.logger import get_logger
from app.models import (
    GenerationOrder, Konspekt, Lecture, Notification, PracticalTask, Presentation, Test, User, Varaq,
)

logger = get_logger(__name__)

CHECK_SECONDS = 10
MAX_PARALLEL = 4  # leaves AI slots for the teachers who are watching
PATIENCE_SECONDS = 15 * 60
MAX_FAILURES = 3
MAX_AGE = timedelta(hours=24)
ADMIN_ALERT_SECONDS = 6 * 3600

# type: (table, column with the content, name in the teacher's notice)
_KINDS = {
    "konspekt": (Konspekt, "content", {"ru": "конспект", "tg": "конспект", "en": "lesson notes"}),
    "lektsiya": (Lecture, "content", {"ru": "лекция", "tg": "лексия", "en": "lecture"}),
    "test": (Test, "questions_json", {"ru": "тест", "tg": "тест", "en": "test"}),
    "prezentatsiya": (Presentation, "slides_json", {"ru": "презентация", "tg": "презентатсия", "en": "presentation"}),
    "amaliy": (PracticalTask, "tasks_json", {"ru": "практическая работа", "tg": "кори амалӣ", "en": "practical work"}),
    "varaq": (Varaq, "blocks_json", {"ru": "рабочий лист", "tg": "варақаи корӣ", "en": "worksheet"}),
}
_LANG = {"Русский": "ru", "Таджикский": "tg", "Английский": "en"}

_running: dict[str, asyncio.Task] = {}
_last_admin_alert = -float(ADMIN_ALERT_SECONDS)


async def save_material(db: AsyncSession, user_id: str, material_type: str, content: dict, arguments: dict) -> str:
    model, column, _ = _KINDS[material_type]
    content["title"] = arguments["topic"]
    item = model(title=arguments["topic"], subject=arguments["subject"], grade=arguments["grade"],
                 owner_id=user_id, **{column: json.dumps(content, ensure_ascii=False)})
    db.add(item)
    await db.flush()
    return item.id


async def enqueue(db: AsyncSession, user_id: str, arguments: dict, items: list[limits.ChargeItem],
                  failures: int = 0) -> str:
    """Saved together with the materials that did succeed, by the caller's commit."""
    order = GenerationOrder(
        user_id=user_id, failures=failures,
        request_json=json.dumps(arguments, ensure_ascii=False),
        waiting_json=_dump(items),
    )
    db.add(order)
    await db.flush()
    logger.info(f"Order {order.id}: {[i.material_type for i in items]} queued for user {user_id}")
    return order.id


async def status(db: AsyncSession, user_id: str, order_id: str) -> dict | None:
    order = await db.get(GenerationOrder, order_id)
    if order is None or order.user_id != user_id:
        return None
    ids = json.loads(order.ids_json)
    done = order.status == "done"
    content = {}
    if done:
        for material_type, item_id in ids.items():
            model, column, _ = _KINDS[material_type]
            item = await db.get(model, item_id)
            if item is not None:
                content[material_type] = json.loads(getattr(item, column))
    return {"status": order.status, "ids": ids, "content": content,
            "queued": None if done else [i.material_type for i in _items(order)]}


def _dump(items: list[limits.ChargeItem]) -> str:
    return json.dumps([{"type": i.material_type, "dirams": i.dirams, "free": i.was_free} for i in items])


def _items(order: GenerationOrder) -> list[limits.ChargeItem]:
    return [limits.ChargeItem(i["type"], i["free"], i["dirams"]) for i in json.loads(order.waiting_json)]


async def run_forever() -> None:
    while True:
        try:
            await _start_waiting()
        except Exception as e:
            logger.error(f"Order queue: {type(e).__name__}: {e}", exc_info=True)
        await asyncio.sleep(CHECK_SECONDS)


async def _start_waiting() -> None:
    async with async_session() as db:
        rows = (await db.execute(
            select(GenerationOrder.id, GenerationOrder.created_at)
            .where(GenerationOrder.status == "waiting").order_by(GenerationOrder.created_at)
        )).all()
    if not rows:
        return
    if ai_service.out_of_credit():
        await _alert_admins(len(rows))
    expired = datetime.now(timezone.utc) - MAX_AGE
    ready = ai_service.seconds_until_ai() <= 0
    for order_id, created_at in rows:
        if len(_running) >= MAX_PARALLEL:
            return
        if order_id not in _running and (ready or created_at < expired):
            task = asyncio.create_task(_work(order_id))
            _running[order_id] = task
            task.add_done_callback(lambda _, key=order_id: _running.pop(key, None))


async def _work(order_id: str) -> None:
    try:
        async with async_session() as db:
            order = await db.get(GenerationOrder, order_id)
            if order is None or order.status != "waiting":
                return
            arguments, items = json.loads(order.request_json), _items(order)
            too_old = order.created_at < datetime.now(timezone.utc) - MAX_AGE

        result: dict = {}
        if not too_old:
            with ai_service.patience(PATIENCE_SECONDS):
                result = await ai_service.generate_all_materials(
                    types=[i.material_type for i in items], **arguments)

        async with async_session() as db:
            order = await db.get(GenerationOrder, order_id)
            if order is None:  # the account was deleted meanwhile
                return
            ids = json.loads(order.ids_json)
            for item in items:
                if result.get(item.material_type):
                    ids[item.material_type] = await save_material(
                        db, order.user_id, item.material_type, result[item.material_type], arguments)
            left = [i for i in items if i.material_type not in ids]
            order.ids_json, order.waiting_json = json.dumps(ids), _dump(left)
            if result.get("errors"):
                order.failures += 1
            give_up = bool(left) and (too_old or order.failures >= MAX_FAILURES)
            if give_up or not left:
                order.status = "done"
                order.finished_at = datetime.now(timezone.utc)
                order.request_json = "{}"  # may hold a whole textbook chapter
                await _tell_teacher(db, order.user_id, arguments["topic"], ids, left)
            user_id = order.user_id
            await db.commit()
        if give_up:
            await limits.refund(limits.Charge(user_id, left), reason="queued generation was not possible")
        logger.info(f"Order {order_id}: made {list(ids)}, left {[i.material_type for i in left]}, closed={give_up or not left}")
    except Exception as e:
        # The order stays waiting and is tried again; MAX_AGE ends it.
        logger.error(f"Order {order_id}: {type(e).__name__}: {e}", exc_info=True)
        await asyncio.sleep(60)


async def _tell_teacher(db: AsyncSession, user_id: str, topic: str, ids: dict,
                        left: list[limits.ChargeItem]) -> None:
    language = (await db.execute(select(User.language).where(User.id == user_id))).scalar() or "Русский"
    if ids:
        db.add(Notification(user_id=user_id, body=get_message("order_ready", language).format(topic=topic)))
    if left:
        names = ", ".join(_KINDS[i.material_type][2][_LANG.get(language, "ru")] for i in left)
        db.add(Notification(user_id=user_id, body=get_message("order_refunded", language).format(
            topic=topic, types=names, amount=f"{sum(i.dirams for i in left) / 100:g}")))


async def _alert_admins(waiting: int) -> None:
    """No key has credit left: only the owner can fix that."""
    global _last_admin_alert
    if time.monotonic() - _last_admin_alert < ADMIN_ALERT_SECONDS:
        return
    _last_admin_alert = time.monotonic()
    body = (f"⚠️ На ключах AI закончились деньги. В очереди заказов: {waiting}. "
            "Пополните счёт AI — заказы выполнятся сами. Через 24 часа деньги за них вернутся учителям.")
    async with async_session() as db:
        for admin_id in (await db.execute(select(User.id).where(User.role == "admin"))).scalars():
            db.add(Notification(user_id=admin_id, body=body))
        await db.commit()
    try:
        from app.telegram import service
        from app.telegram.api import TelegramClient
        chats = sorted(await service.all_admin_ids())
        if chats:
            async with TelegramClient() as client:
                for chat_id in chats:
                    try:
                        await client.send_message(chat_id, body)
                    except Exception as e:
                        logger.error(f"AI credit alert not sent to a Telegram admin: {type(e).__name__}")
    except Exception as e:
        logger.error(f"AI credit alert: Telegram is not available: {type(e).__name__}")
