"""Many teachers at once and an AI without tokens, against a fake provider.

    python -m tests.test_generation_orders

No tokens are spent and nothing is sent to Telegram. Needs only the database.
"""
import asyncio
import collections
import time
from types import SimpleNamespace

import httpx
from sqlalchemy import delete, select, text

from app import ai_service, generation_orders as orders, limits
from app.database import async_session, init_db
from app.models import BalanceTransaction, GenerationOrder, Konspekt, Notification, Test, User
from app.routers import materials
from app.schemas import GenerateAllRequest

FAIL: list[str] = []


def check(name, condition, detail=""):
    print(("  PASS  " if condition else "  FAIL  ") + name + (f"   [{detail}]" if detail else ""))
    if not condition:
        FAIL.append(name)


async def make_user(dirams: int) -> str:
    async with async_session() as db:
        user = User(full_name="queue test", hashed_password="x", language="Таджикский", balance_dirams=dirams)
        db.add(user)
        await db.commit()
        return user.id


class Provider:
    """Answers like the real one; `mode` decides how."""
    mode = "ok"
    per_window = 10**9
    window = 3.0
    hits = collections.Counter()
    _start = 0.0
    _used = 0

    async def post(self, url, headers, json):
        cls = Provider
        await asyncio.sleep(0.05)
        now = time.monotonic()
        if now - cls._start > cls.window:
            cls._start, cls._used = now, 0
        if cls.mode == "no_credit":
            code = 402
        elif cls.mode == "down":
            code = 503
        elif cls._used >= cls.per_window:
            code = 429
        else:
            cls._used += 1
            code = 200
        cls.hits[code] += 1
        body = "not json at all" if cls.mode == "garbage" else '{"answer": "ok"}'
        return httpx.Response(code, headers={"retry-after": "5"} if code == 429 else {},
                              json={"choices": [{"message": {"content": body}}], "usage": {}})

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


async def fake_material(material_type, topic, **_):
    """generate_material without its prompt and quality rules: the AI call is the real code."""
    return await ai_service._call_ai("s", "u", "Русский", f"{material_type} {topic}")


def reset(mode, per_window=10**9):
    Provider.mode, Provider.per_window, Provider._used = mode, per_window, 0
    Provider.hits.clear()
    ai_service._key_blocked_until.clear()
    ai_service._keys_without_credit.clear()


async def order_lesson(uid, topic, types=("konspekt",)):
    user = SimpleNamespace(id=uid, language="Таджикский", role="user")
    data = GenerateAllRequest(topic=topic, subject="Физика", language="Русский", level="Средний",
                              grade="7 класс", types=list(types))
    async with async_session() as db:
        payload = await materials._generate_all_impl(data, user, db)
        await db.commit()
        return payload


async def balance(uid):
    return await limits.current_balance(uid)


async def drain(seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        await orders._start_waiting()
        await asyncio.sleep(0.3)
        async with async_session() as db:
            left = (await db.execute(select(GenerationOrder.id).where(
                GenerationOrder.user_id.in_(USERS), GenerationOrder.status == "waiting"))).all()
        if not left and not orders._running:
            return True
    return False


USERS: list[str] = []


async def count(model, uid):
    async with async_session() as db:
        return len((await db.execute(select(model.id).where(model.owner_id == uid))).all())


async def notices(uid):
    async with async_session() as db:
        return list((await db.execute(select(Notification.body).where(Notification.user_id == uid))).scalars())


async def main():
    await init_db()
    async with async_session() as db:
        if (await db.execute(select(GenerationOrder.id).where(GenerationOrder.status == "waiting"))).first():
            raise SystemExit("Real orders are waiting in this database; not touching them.")

    async def no_quota(user):
        return None

    async def no_alert(waiting):
        ALERTS.append(waiting)

    ALERTS: list[int] = []
    real_client, real_sleep = httpx.AsyncClient, asyncio.sleep
    ai_service.httpx.AsyncClient = lambda **_: Provider()
    ai_service.generate_material = fake_material
    materials.enforce_generation_quota = no_quota
    orders._alert_admins = no_alert
    if hasattr(ai_service.settings, "AI_DRY_RUN"):
        ai_service.settings.AI_DRY_RUN = False
    ai_service.settings.AI_API_KEY = "fake-key-1"
    for n in (2, 3, 4, 5):
        setattr(ai_service.settings, f"AI_API_KEY_{n}", "")

    try:
        print("50 teachers at once, no limit reached")
        reset("ok")
        USERS.extend([await make_user(1000) for _ in range(50)])
        t0 = time.monotonic()
        got = await asyncio.gather(*(order_lesson(u, f"Мавзӯъ {i}") for i, u in enumerate(USERS)),
                                   return_exceptions=True)
        check("all 50 made at once", all(isinstance(g, dict) and g["ids"] for g in got), f"{time.monotonic()-t0:.1f}s")
        check("each paid 1 somoni", {await balance(u) for u in USERS} == {900})

        print("50 at once, the provider allows 10 a window, short patience")
        reset("ok", per_window=10)
        materials.LIVE_PATIENCE_SECONDS = 8
        t0 = time.monotonic()
        got = await asyncio.gather(*(order_lesson(u, f"Навбат {i}") for i, u in enumerate(USERS)),
                                   return_exceptions=True)
        errors = [g for g in got if not isinstance(g, dict)]
        waiting = [g for g in got if isinstance(g, dict) and g["order_id"]]
        check("nobody got an error", not errors, str(errors[:1]))
        check("some were queued", bool(waiting), f"{len(waiting)} queued, {50-len(waiting)} at once")
        check("the queue finished", await drain(60), f"{time.monotonic()-t0:.0f}s, provider answers {dict(Provider.hits)}")
        check("each has exactly 2 materials", {await count(Konspekt, u) for u in USERS} == {2})
        check("each paid exactly 2 somoni", {await balance(u) for u in USERS} == {800})

        print("No credit, then a top-up")
        a, b = USERS[0], USERS[1]
        reset("no_credit")
        t0 = time.monotonic()
        payload = await order_lesson(a, "Оптика", ["konspekt", "test"])
        check("queued at once, no error", bool(payload["order_id"]) and payload["queued"] == ["konspekt", "test"],
              f"{time.monotonic()-t0:.1f}s")
        check("known to be out of credit", ai_service.out_of_credit())
        check("money is held", await balance(a) == 600)
        await orders._start_waiting()
        check("admins are alerted, the AI is left alone", ALERTS and not orders._running, str(ALERTS[:1]))
        async with async_session() as db:
            check("another user cannot see the order", await orders.status(db, b, payload["order_id"]) is None)
            state = await orders.status(db, a, payload["order_id"])
        check("the page sees it waiting", state["status"] == "waiting" and state["queued"] == ["konspekt", "test"])
        Provider.mode = "ok"
        ai_service._key_blocked_until.clear()  # ten minutes later
        check("made after the top-up", await drain(20))
        check("the top-up is noticed", not ai_service.out_of_credit())
        async with async_session() as db:
            state = await orders.status(db, a, payload["order_id"])
        check("the page gets both", set(state["ids"]) == {"konspekt", "test"} == set(state["content"]))
        check("test saved once, paid once", await count(Test, a) == 1 and await balance(a) == 600)
        check("told in Tajik", any("тайёр шуд: Оптика" in n for n in await notices(a)))

        print("The AI cannot write this topic")
        reset("garbage")
        payload = await order_lesson(b, "ыыы")
        check("first an order, not an error", bool(payload["order_id"]))
        check("given up after 3 tries", await drain(40))
        check("money is back", await balance(b) == 800, str(await balance(b)))
        check("told that the money is back", any("1 сомонӣ" in n for n in await notices(b)), str(await notices(b)))

        print("Out of credit for more than a day")
        reset("no_credit")
        payload = await order_lesson(b, "Дер")
        async with async_session() as db:
            await db.execute(text("UPDATE generation_orders SET created_at = now() - interval '25 hours' WHERE id = :i"),
                             {"i": payload["order_id"]})
            await db.commit()
        check("closed", await drain(10))
        check("money is back", await balance(b) == 800)

        print("The provider is down")
        reset("down")
        ai_service.asyncio.sleep = lambda s: real_sleep(min(s, 0.05))
        payload = await order_lesson(b, "Афтод")
        ai_service.asyncio.sleep = real_sleep
        check("queued, no error", bool(payload["order_id"]), str(dict(Provider.hits)))
        reset("ok")
        check("made when it is back", await drain(20))
    finally:
        asyncio.sleep = real_sleep
        httpx.AsyncClient = real_client
        for task in list(orders._running.values()):
            task.cancel()
        async with async_session() as db:
            for model in (Konspekt, Test):
                await db.execute(delete(model).where(model.owner_id.in_(USERS)))
            for model in (GenerationOrder, Notification, BalanceTransaction):
                await db.execute(delete(model).where(model.user_id.in_(USERS)))
            await db.execute(delete(User).where(User.id.in_(USERS)))
            await db.commit()

    print("\nFAILED: " + ", ".join(FAIL) if FAIL else "\nAll passed")
    raise SystemExit(bool(FAIL))


if __name__ == "__main__":
    asyncio.run(main())
