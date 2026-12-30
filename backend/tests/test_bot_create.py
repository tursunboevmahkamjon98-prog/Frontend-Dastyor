"""Making a material inside the payment bot, end to end.

Needs a running backend and its database; Telegram itself is faked, so no
token is used and nothing is sent anywhere. Run the backend with
AI_DRY_RUN=true to spend no AI money (only if app/config.py has that setting;
without it real AI calls are made and paid for):

    DASTYOR_TEST_BASE=http://127.0.0.1:8010 python -m tests.test_bot_create
"""
import asyncio, io, json, os, random, sys, uuid, zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = os.environ.get("DASTYOR_TEST_BASE", "http://127.0.0.1:8010")
os.environ["TELEGRAM_BACKEND_URL"] = BASE
os.environ["TELEGRAM_SMS_WATCHER_BOT_TOKEN"] = "0:fake"
os.environ["TELEGRAM_SMS_WATCHER_TRUSTED_ID"] = "1"

import httpx
from sqlalchemy import text

from app.auth import hash_password
from app.database import async_session
from app.telegram import material_maker as mm, service, watcher_extras as wx
from app.telegram.sms_watcher import SmsWatcherBot

FAIL = []
CHAT = random.randint(10**11, 10**12)
PHONE = "+992" + "".join(str(random.randint(0, 9)) for _ in range(9))
PASSWORD = "TestParol123!"
UID = str(uuid.uuid4())


def check(name, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"   [{detail}]" if detail else ""))
    if not ok:
        FAIL.append(name)


class FakeTelegram:
    def __init__(self):
        self.log, self.files, self._id = [], [], 100

    async def call(self, method, payload=None, *, files=None, attempts=None):
        self.log.append((method, payload or {}))
        if files:
            self.files.append(files["document"])
        return {}

    async def send_message(self, chat_id, body, *, reply_markup=None, **_):
        self._id += 1
        self.log.append(("sendMessage", {"text": body, "reply_markup": reply_markup, "message_id": self._id}))
        return {"message_id": self._id}

    async def delete_message(self, chat_id, message_id):
        return True

    async def aclose(self):
        pass

    def texts(self):
        return [p["text"] for m, p in self.log if "text" in p]

    def buttons(self):
        for _, p in reversed(self.log):
            if (p.get("reply_markup") or {}).get("inline_keyboard"):
                return [b for row in p["reply_markup"]["inline_keyboard"] for b in row]
        return []


class Teacher:
    """Taps and types like a person: only buttons that are on the screen."""

    def __init__(self, bot):
        self.bot, self.tg, self.message = bot, bot.client, 0

    async def say(self, body):
        self.message += 1
        await self.bot.handle_update({"message": {
            "text": body, "message_id": self.message, "chat": {"id": CHAT, "type": "private"},
            "from": {"id": CHAT, "username": None, "first_name": "Test"}}})

    def screen(self):
        for m, p in reversed(self.tg.log):
            if (p.get("reply_markup") or {}).get("inline_keyboard"):
                return p.get("message_id")

    async def tap(self, label, message_id=None):
        button = next((b for b in self.tg.buttons() if label in b["text"]), None)
        assert button, f"no button {label!r} among {[b['text'] for b in self.tg.buttons()]}"
        await self.tap_data(button["callback_data"], message_id)

    async def tap_data(self, data, message_id=None):
        await self.bot.handle_update({"callback_query": {
            "id": "1", "data": data, "from": {"id": CHAT},
            "message": {"message_id": message_id or self.screen(), "chat": {"id": CHAT}}}})

    async def order(self, kind, topic, grade="7", subject="Биология", language="Тоҷикӣ"):
        await self.say(wx.T_CREATE)
        for label in (kind, grade, subject, language):
            await self.tap(label)
        await self.say(topic)

    async def finish(self):
        job = self.bot.maker._jobs.get(CHAT)
        if job:
            await asyncio.wait_for(job, 600)
        await asyncio.sleep(0)


async def sql(q, **p):
    async with async_session() as db:
        result = await db.execute(text(q), p)
        rows = result.all() if result.returns_rows else None
        await db.commit()
        return rows


async def set_balance(dirams):
    await sql("UPDATE users SET balance_dirams=:b WHERE id=:u", b=dirams, u=UID)


async def balance():
    return (await sql("SELECT balance_dirams FROM users WHERE id=:u", u=UID))[0][0]


async def cleanup():
    for table, col in (("balance_transactions", "user_id"), ("konspekts", "owner_id"), ("lectures", "owner_id"),
                       ("presentations", "owner_id"), ("tests", "owner_id"), ("practical_tasks", "owner_id"),
                       ("telegram_accounts", "user_id")):
        await sql(f"DELETE FROM {table} WHERE {col}=:u", u=UID)
    await sql("DELETE FROM rate_limit_attempts WHERE key=:u", u=UID)
    await sql("DELETE FROM telegram_bot_users WHERE chat_id=:c", c=CHAT)
    await sql("DELETE FROM users WHERE id=:u", u=UID)


async def library_checks(bot, me, tg):
    from app.models import Konspekt, Presentation, Test, User

    async def settle():
        await asyncio.wait_for(bot.library._tasks[CHAT], 120)

    async def tap(label):
        await me.tap(label)
        await settle()

    def labels():
        return [b["text"] for b in tg.buttons()]

    print("\n10. My materials")
    for table in ("konspekts", "lectures", "tests", "presentations", "practical_tasks"):
        await sql(f"DELETE FROM {table} WHERE owner_id=:u", u=UID)
    await me.say(wx.T_MATERIALS)
    await settle()
    check("empty library offers to make one", "ягон мавод надоред" in tg.texts()[-1] and wx.T_CREATE in labels())

    other = str(uuid.uuid4())
    body = json.dumps({"main_content": "Матн", "language": "Таджикский", "questions": [], "slides": [
        {"title": "Слайд", "bullet_points": ["Матн"]}]}, ensure_ascii=False)
    async with async_session() as db:
        db.add(User(id=other, full_name="Other", phone=PHONE[:-2] + "xx", hashed_password="x"))
        await db.flush()
        for i in range(10):
            db.add(Konspekt(title=f"Мавзӯи {i}", subject="Биология", grade="7 класс", content=body, owner_id=UID))
        db.add(Test(title="Атомҳо", subject="Химия", grade="8 класс", questions_json=body, owner_id=UID))
        db.add(Presentation(title="Вулқонҳо", subject="География", grade="10 класс", slides_json=body, owner_id=UID))
        db.add(Konspekt(id="f" * 36, title="Бегона", subject="Биология", grade="7 класс", content=body, owner_id=other))
        await db.commit()
    try:
        await me.say("/materials")
        await settle()
        check("all of mine, nobody else's", "ман: 12" in tg.texts()[-1], tg.texts()[-1].split("\n")[0])
        check("first page of two", "1 / 2" in labels() and sum("· " in x for x in labels()) == 8, str(labels()))
        await tap("▶️")
        check("second page", "2 / 2" in labels() and sum("· " in x for x in labels()) == 4)
        await tap("Синф")
        check("only classes I have, in order", labels()[:3] == ["Синфи 7 (10)", "Синфи 8 (1)", "Синфи 10 (1)"], str(labels()))
        await tap("Синфи 7")
        check("class filter", "филтр: 10" in tg.texts()[-1] and "✔️ Синфи 7" in labels())
        await tap("Фан")
        check("other filters narrow the choices", labels()[0] == "Биология (10)" and "Химия" not in str(labels()))
        await tap("Бозгашт")
        await tap("Тоза")
        await tap("Навъ")
        await tap("Презентатсия")
        check("type filter", "филтр: 1" in tg.texts()[-1])
        before = await balance()
        await tap("Вулқонҳо")
        check("card", "Фан: География" in tg.texts()[-1] and labels()[0] == "📊 PowerPoint", tg.texts()[-1].replace("\n", " | "))
        tg.files.clear()
        await tap("PowerPoint")
        check("PowerPoint again, free", [f[0] for f in tg.files] == ["Презентатсия - Вулқонҳо.pptx"] and await balance() == before)
        bot.library._views.clear()  # the bot restarted
        await tap("Рӯйхат")
        check("back to the list, also after a restart", "ман: 12" in tg.texts()[-1])
        await tap("Навъ")
        await tap("Тест")
        await tap("Атомҳо")
        tg.files.clear()
        await tap("Word")
        await tap("PDF")
        check("Word and PDF of a test", len(tg.files) == 2 and tg.files[1][1][:4] == b"%PDF", str([f[0] for f in tg.files]))
        tg.files.clear()
        await me.tap_data("ml:get:konspekt:" + "f" * 36 + ":docx")
        await settle()
        check("another teacher's material stays closed", not tg.files and "ёфт нашуд" in tg.texts()[-1])
        good, bot.maker._http = bot.maker._http, httpx.AsyncClient(base_url="http://127.0.0.1:9", timeout=5)
        await me.say(wx.T_MATERIALS)
        await settle()
        await bot.maker._http.aclose()
        bot.maker._http = good
        check("backend down: told so", "Ҳозир нашуд" in tg.texts()[-1])
    finally:
        await sql("DELETE FROM konspekts WHERE owner_id=:u", u=other)
        await sql("DELETE FROM users WHERE id=:u", u=other)


async def main():
    from app.models import User
    async with async_session() as db:
        db.add(User(id=UID, full_name="Test Muallim", phone=PHONE, hashed_password=hash_password(PASSWORD),
                    language="Таджикский", balance_dirams=1000))
        await db.commit()
    bot = SmsWatcherBot()
    await bot.client.aclose()
    bot.client = tg = FakeTelegram()
    me = Teacher(bot)
    await wx.ensure_audience_table()
    try:
        print("\n1. Login first, then straight into the flow")
        await me.say(wx.T_CREATE)
        check("asks to log in", "ворид шавед" in tg.texts()[-1])
        await me.say(PHONE)
        await me.say(PASSWORD)
        check("continues with 'what shall we make'", "Чӣ созем" in tg.texts()[-1], tg.texts()[-1][:60])

        print("\n2. One konspekt")
        for label in ("Конспект", "7", "Биология", "Тоҷикӣ"):
            await me.tap(label)
        await me.say("ab")
        check("too short topic is refused", "Мавзӯи дарсро бо матн" in tg.texts()[-1])
        await me.say("Фотосинтез")
        check("summary shows price and balance", "Нарх: 1" in tg.texts()[-1] and "10" in tg.texts()[-1],
              tg.texts()[-1].replace("\n", " | "))
        screen = me.screen()
        await asyncio.gather(me.tap_data("mk:go", screen), me.tap_data("mk:go", screen))
        await me.say(wx.T_CREATE)
        check("a second one waits for the first", "ҳоло сохта мешавад" in tg.texts()[-1])
        await me.finish()
        check("double tap paid once", await balance() == 900, f"{await balance()}")
        names = [f[0] for f in tg.files]
        check("Word and PDF arrived", names == ["Конспект - Фотосинтез.docx", "Конспект - Фотосинтез.pdf"], str(names))
        check("the files are real", len(tg.files) == 2 and zipfile.is_zipfile(io.BytesIO(tg.files[0][1]))
              and tg.files[1][1][:4] == b"%PDF")
        rows = await sql("SELECT title, subject, grade FROM konspekts WHERE owner_id=:u", u=UID)
        check("saved in the site library", [tuple(r) for r in rows] == [("Фотосинтез", "Биология", "7 класс")], str(rows))
        check("result shows the balance", "Баланс: 9" in tg.texts()[-1], tg.texts()[-1].replace("\n", " | "))

        print("\n3. Another topic with the same class and subject")
        await me.tap("Мавзӯи дигар")
        check("asks only for the topic", "Синф: 7" in tg.texts()[-1] and "мавзӯи дарсро" in tg.texts()[-1])
        await me.tap("Бекор")
        await me.say("Салом")
        check("cancel really cancels", await balance() == 900 and not bot.maker.wants_text(CHAT))

        print("\n4. All five")
        tg.files.clear()
        await me.order("Ҳамаи", "Ҳуҷайра")
        await me.tap("Созед")
        await me.finish()
        names = [f[0] for f in tg.files]
        # The dry-run AI answer has no practical tasks in it, so that one
        # material fails there: a ready-made test of a partial result.
        partial = "Сохта нашуд" in tg.texts()[-1]
        check("Word + PDF each, the deck as .pptx", len(names) == (7 if partial else 9)
              and [n for n in names if n.startswith("Презентатсия")] == ["Презентатсия - Ҳуҷайра.pptx"], str(names))
        check("paid only for what was made", await balance() == (500 if partial else 400), f"{await balance()}")
        print("   ", tg.texts()[-1].replace("\n", " | "))

        print("\n5. Balance too low")
        await set_balance(50)
        await me.order("Тест", "Барг")
        labels = [b["text"] for b in tg.buttons()]
        check("offers a top-up, not 'make it'", any("Пур кардан" in x for x in labels) and not any("Созед" in x for x in labels), str(labels))
        await me.tap_data("mk:topup")
        check("top-up opens", CHAT in bot._selftopup)
        await me.say(wx.T_CREATE)
        check("leaving the top-up works", CHAT not in bot._selftopup)

        print("\n6. The money went elsewhere between the summary and the tap")
        await set_balance(100)
        await me.order("Тест", "Барг")
        await set_balance(0)
        await me.tap("Созед")
        await me.finish()
        check("told, nothing charged", any("Баланс кифоя нест" in x for x in tg.texts()[-2:]) and await balance() == 0,
              tg.texts()[-1])

        print("\n7. Backend unreachable")
        await set_balance(300)
        good, bot.maker._http = bot.maker._http, httpx.AsyncClient(base_url="http://127.0.0.1:9", timeout=5)
        await me.order("Тест", "Барг")
        await me.tap("Созед")
        await me.finish()
        await bot.maker._http.aclose()
        bot.maker._http = good
        check("told, nothing charged", "Алоқа бо сервер" in tg.texts()[-1] and await balance() == 300, tg.texts()[-1][:60])

        print("\n8. Old buttons and a restart")
        await me.tap_data("mk:t:test", 5)
        check("an old button explains itself", "кӯҳна" in tg.texts()[-1])
        await service.set_state(mm.JOBS_STATE_KEY, json.dumps([CHAT]))
        await bot.maker.report_interrupted()
        check("interrupted teacher is told", "аз нав оғоз шуд" in tg.texts()[-1])
        check("only once", json.loads(await service.get_state(mm.JOBS_STATE_KEY)) == [])

        print("\n9. The bot stops in the middle: money comes back")
        await set_balance(500)
        await me.order("Ҳамаи", "Решаи растанӣ")
        before = await balance()
        await me.tap("Созед")
        for _ in range(200):
            if await balance() < before:
                break
            await asyncio.sleep(0.02)
        taken = await balance()
        bot.maker._jobs[CHAT].cancel()
        await asyncio.sleep(15)
        made = sum([(await sql(f"SELECT COUNT(*) FROM {t} WHERE owner_id=:u AND title='Решаи растанӣ'", u=UID))[0][0]
                    for t in ("konspekts", "lectures", "tests", "presentations", "practical_tasks")])
        check("paid exactly for what was saved", await balance() == before - 100 * made,
              f"taken to {taken}, now {await balance()}, saved {made}")
        check("remembered for the next start", CHAT in json.loads(await service.get_state(mm.JOBS_STATE_KEY)))
        await service.set_state(mm.JOBS_STATE_KEY, "[]")
        await library_checks(bot, me, tg)
        too_long = [p["reply_markup"] for _, p in tg.log if any(
            len(b.get("callback_data", "").encode()) > 64
            for row in (p.get("reply_markup") or {}).get("inline_keyboard", []) for b in row)]
        check("button data within Telegram's 64 bytes", not too_long)
    finally:
        await bot.maker.aclose()
        await cleanup()
    print(f"\n{'ALL PASSED' if not FAIL else 'FAILED: ' + ', '.join(FAIL)}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
