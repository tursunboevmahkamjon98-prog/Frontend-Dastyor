import asyncio
import sys
import uuid

from fastapi import HTTPException
from sqlalchemy import text

from app import limits
from app.config import get_settings
from app.database import async_session

FAIL = []


def check(name, condition, detail=""):
    print(("  PASS  " if condition else "  FAIL  ") + name + (f"   [{detail}]" if detail else ""))
    if not condition:
        FAIL.append(name)


async def make_user(balance_dirams: int, free_used: bool) -> str:
    uid = str(uuid.uuid4())
    async with async_session() as db:
        await db.execute(
            text(
                "INSERT INTO users (id, full_name, hashed_password, language, role, "
                " balance_dirams, free_generation_used, phone_verified, is_premium, "
                " free_konspekt_used, free_lektsiya_used, free_test_used, "
                " free_prezentatsiya_used, free_amaliy_used, free_igra_used, free_varaq_used, created_at) "
                "VALUES (:id, 'race test', 'x', 'Русский', 'user', :bal, :free_flag, "
                "        false, false, :spent, :spent, :spent, "
                "        :spent, :spent, :spent, :spent, now())"
            ),
            {
                "id": uid,
                "bal": balance_dirams,
                "free_flag": free_used,
                "spent": get_settings().FREE_GENERATIONS_PER_TYPE if free_used else 0,
            },
        )
        await db.commit()
    return uid


async def cleanup(uid: str):
    async with async_session() as db:
        await db.execute(text("DELETE FROM balance_transactions WHERE user_id = :u"), {"u": uid})
        await db.execute(text("DELETE FROM users WHERE id = :u"), {"u": uid})
        await db.commit()


async def state(uid: str, mtype: str = "konspekt"):
    column = limits.FREE_SLOT_COLUMN[mtype]
    async with async_session() as db:
        row = (await db.execute(
            text(f"SELECT balance_dirams, {column} FROM users WHERE id = :u"),
            {"u": uid},
        )).first()
        ledger = (await db.execute(
            text("SELECT count(*) FROM balance_transactions WHERE user_id = :u"), {"u": uid}
        )).scalar()
    return row[0], row[1], ledger


async def try_reserve(uid, types):
    try:
        return await limits.reserve(uid, types)
    except HTTPException as e:
        return e.status_code


async def test_no_free():
    print("\n1. 20 simultaneous reservations against an empty balance: nothing is free")
    uid = await make_user(0, False)
    try:
        results = await asyncio.gather(*[try_reserve(uid, ["konspekt"]) for _ in range(20)])
        check("all got 402", results == [402] * 20, str(results))
        balance, _, ledger = await state(uid)
        check("balance untouched at 0", balance == 0, f"balance={balance}")
        check("no ledger rows", ledger == 0, f"rows={ledger}")
    finally:
        await cleanup(uid)


async def test_balance_not_overspent():
    print("\n2. Thirty simultaneous reservations against a 350-diram balance")
    uid = await make_user(350, True)
    try:
        results = await asyncio.gather(*[try_reserve(uid, ["test"]) for _ in range(30)])
        granted = [r for r in results if not isinstance(r, int)]
        check("exactly three reservations granted (350 / 100)",
              len(granted) == 3, f"granted={len(granted)}")
        balance, _, ledger = await state(uid)
        check("the 50 that buy nothing stay, never negative", balance == 50, f"balance={balance}")
        check("three ledger rows", ledger == 3, f"rows={ledger}")
    finally:
        await cleanup(uid)


async def test_all_or_nothing():
    print("\n3. generate-all (4 types) against a balance that covers only 1")
    uid = await make_user(100, True)
    try:
        result = await try_reserve(uid, ["konspekt", "test", "prezentatsiya", "lektsiya"])
        check("refused with 402", result == 402, f"result={result}")
        balance, _, ledger = await state(uid)
        check("nothing was taken — balance still 100", balance == 100, f"balance={balance}")
        check("no ledger rows written for the refused request", ledger == 0, f"rows={ledger}")
    finally:
        await cleanup(uid)


async def test_refund():
    print("\n4. Reserve then refund (the AI-failed path)")
    uid = await make_user(200, True)
    try:
        charge = await limits.reserve(uid, ["konspekt"])
        balance, _, _ = await state(uid)
        check("charged 100", balance == 100, f"balance={balance}")
        await limits.refund(charge, reason="test")
        balance, _, ledger = await state(uid)
        check("refunded back to 200", balance == 200, f"balance={balance}")
        check("both movements recorded (charge + refund)", ledger == 2, f"rows={ledger}")
    finally:
        await cleanup(uid)


async def test_partial_refund():
    print("\n6. generate-all where 2 of 4 types fail")
    uid = await make_user(500, True)
    try:
        charge = await limits.reserve(uid, ["konspekt", "test", "prezentatsiya", "lektsiya"])
        balance, _, _ = await state(uid)
        check("charged 4 x 100", balance == 100, f"balance={balance}")
        await limits.refund(charge, ["test", "lektsiya"], reason="test")
        balance, _, _ = await state(uid)
        check("refunded exactly 2 x 100", balance == 300, f"balance={balance}")
    finally:
        await cleanup(uid)


async def main():
    for t in (test_no_free, test_balance_not_overspent, test_all_or_nothing,
              test_refund, test_partial_refund):
        await t()
    print()
    if FAIL:
        print(f"{len(FAIL)} FAILED: {FAIL}")
        sys.exit(1)
    print("all limit checks passed")


if __name__ == "__main__":
    asyncio.run(main())
