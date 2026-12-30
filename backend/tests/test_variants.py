"""Paper variants of a test, without a running
server and without AI:  python -m tests.test_variants"""

import asyncio
import io
import sys
import uuid

import docx
import httpx
from sqlalchemy import text

from app import test_variants as tv
from app.auth import create_access_token, hash_password
from app.config import get_settings
from app.database import async_session, engine, init_db

FAIL = []


def check(name, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"   [{detail}]" if detail and not ok else ""))
    if not ok:
        FAIL.append(name)


def q(kind, n, options=4, right=0, **more):
    base = {"type": kind, "question": f"Савол {n}?", "options": [f"ҷавоб {n}-{i}" for i in range(options)],
            "correct_index": right, "explanation": f"Шарҳ {n}"}
    if kind == "multiple_select":
        base["correct_indices"] = [0, 2]
    if kind == "open_ended":
        base = {"type": kind, "question": f"Савол {n}?", "model_answer": "намуна"}
    return {**base, **more}


TEST = {"title": "Фотосинтез", "subject": "Биология", "grade": "6 класс", "language": "Таджикский", "questions": [
    q("multiple_choice", 1), q("multiple_choice", 2, right=1), q("true_false", 3, options=2, right=1),
    q("open_ended", 4), q("multiple_select", 5), q("multiple_choice", 6, right=3),
    q("multiple_choice", 7, right=2), q("multiple_choice", 8, right=1),
    q("multiple_choice", 9, right=3, options=4), q("multiple_choice", 10)]}
TEST["questions"][8]["options"][3] = "Ҳамаи ҷавобҳо дуруст"


async def make_user(role="user", balance=0, free_used=True) -> str:
    uid = str(uuid.uuid4())
    async with async_session() as db:
        await db.execute(
            text(
                "INSERT INTO users (id, full_name, hashed_password, language, role, "
                " balance_dirams, free_generation_used, phone_verified, is_premium, "
                " free_konspekt_used, free_lektsiya_used, free_test_used, "
                " free_prezentatsiya_used, free_amaliy_used, free_igra_used, free_varaq_used, created_at) "
                "VALUES (:id, 'variants test', :pw, 'Русский', :role, :bal, :free, "
                "        false, false, :spent, :spent, :spent, :spent, :spent, :spent, :spent, now())"
            ),
            {
                "id": uid, "pw": hash_password("x"), "role": role, "bal": balance,
                "free": free_used,
                "spent": get_settings().FREE_GENERATIONS_PER_TYPE if free_used else 0,
            },
        )
        await db.commit()
    return uid


def variants():
    print("variants")
    made = [tv.make(TEST, v) for v in range(1, 5)]
    check("variant 1 is the test itself", [x["question"] for x in made[0]["questions"]] == [x["question"] for x in TEST["questions"]])
    for v, item in enumerate(made, 1):
        ok = sorted(item["_source"]) == list(range(10))
        for place, i in enumerate(item["_source"]):
            old, new = TEST["questions"][i], item["questions"][place]
            ok &= new["question"] == old["question"] and sorted(new.get("options") or []) == sorted(old.get("options") or [])
            if old["type"] in ("multiple_choice", "true_false"):
                ok &= new["options"][new["correct_index"]] == old["options"][old["correct_index"]]
            if old["type"] == "multiple_select":
                ok &= {new["options"][k] for k in new["correct_indices"]} == {old["options"][k] for k in old["correct_indices"]}
        check(f"variant {v}: every question once, right answers follow", ok)
        check(f"variant {v}: open question last" if v > 1 else "variant 1 untouched",
              v == 1 or item["questions"][-1]["type"] == "open_ended")
        fixed = item["questions"][item["_source"].index(8)]
        check(f"variant {v}: 'all of the above' stays last", fixed["options"][3].startswith("Ҳамаи"))
    check("same print every time", tv.make(TEST, 3) == tv.make(TEST, 3))
    same = max(sum(a == b for a, b in zip(made[i]["_source"][:9], made[j]["_source"][:9])) for i in range(4) for j in range(i))
    check("neighbours do not share places", same <= 1, same)
    letters = [[x.get("correct_index") for x in m["questions"] if x["type"] == "multiple_choice"] for m in made]
    check("keys differ", len({tuple(x) for x in letters}) == 4)
    for build in (tv.build_docx, tv.build_pdf):
        for language in ("Таджикский", "Русский", "Английский"):
            data = build({**TEST, "language": language}, 4, True).getvalue()
            check(f"{build.__name__} {language}", len(data) > 10000)
    body = docx.Document(io.BytesIO(tv.build_docx(TEST, 2, True).getvalue()))
    whole = " ".join(p.text for p in body.paragraphs)
    check("word: each question in both variants", all(whole.count(f"Савол {n}?") == 2 for n in range(1, 11)))
    check("word: explanations are not printed", "Шарҳ" not in whole)


async def api():
    from app.main import app
    await init_db()
    uid = await make_user()
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t/api", timeout=60)
    me = {"Authorization": f"Bearer {create_access_token(uid)}"}
    try:
        print("variants endpoint")
        body = {"content": TEST, "count": 3, "format": "pdf"}
        r = await client.post("/materials/test-variants", json=body, headers=me)
        check("pdf", r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200] if r.status_code != 200 else "")
        check("needs login", (await client.post("/materials/test-variants", json=body)).status_code in (401, 403))
        check("5 variants refused", (await client.post("/materials/test-variants", json={**body, "count": 5}, headers=me)).status_code == 422)
        check("empty test refused", (await client.post("/materials/test-variants", json={"content": {}}, headers=me)).status_code == 400)

    finally:
        await client.aclose()
        async with async_session() as db:
            await db.execute(text("DELETE FROM users WHERE id=:u"), {"u": uid})
            await db.commit()
        await engine.dispose()


variants()
asyncio.run(api())
print(f"\n{len(FAIL)} failed" if FAIL else "\nall passed")
sys.exit(bool(FAIL))
