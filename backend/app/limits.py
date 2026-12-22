import uuid
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlalchemy import text

from app.database import async_session
from app.i18n import get_message
from app.logger import get_logger

logger = get_logger(__name__)

# One material costs 1 somoni, the same price the tariffs are sold at
# (50 somoni -> 50 materials).
GENERATION_PRICE_DIRAMS = 100

FREE_SLOT_COLUMN = {
    "konspekt": "free_konspekt_used",
    "lektsiya": "free_lektsiya_used",
    "test": "free_test_used",
    "prezentatsiya": "free_prezentatsiya_used",
    "amaliy": "free_amaliy_used",
}

PILOT_FREE_FOR_ALL = False


@dataclass
class Charge:
    user_id: str
    items: list["ChargeItem"] = field(default_factory=list)

    @property
    def dirams(self) -> int:
        return sum(i.dirams for i in self.items)

    @property
    def free_count(self) -> int:
        return sum(1 for i in self.items if i.was_free)

    def __bool__(self) -> bool:
        return bool(self.items)


@dataclass
class ChargeItem:
    material_type: str
    was_free: bool
    dirams: int


class InsufficientBalance(HTTPException):
    def __init__(self, language: str = "Русский"):
        super().__init__(status_code=402, detail=get_message("insufficient_balance", language))


class DailyLimitReached(HTTPException):
    def __init__(self, language: str = "Русский"):
        super().__init__(status_code=402, detail=get_message("daily_limit_reached", language))


async def _claim_balance(conn, user_id: str, dirams: int) -> int | None:
    """Take `dirams` off the balance in one statement, only if it covers
    them - two generations started at once cannot both spend the same
    money. Returns the new balance, or None when it was too low."""
    return (await conn.execute(
        text(
            "UPDATE users SET balance_dirams = balance_dirams - :amt "
            "WHERE id = :uid AND balance_dirams >= :amt "
            "RETURNING balance_dirams"
        ),
        {"uid": user_id, "amt": dirams},
    )).scalar()


async def _ledger(conn, *, user_id: str, kind: str, amount: int, before: int, after: int,
                  material_type: str | None = None, reason: str | None = None,
                  actor_id: str | None = None) -> None:
    await conn.execute(
        text(
            "INSERT INTO balance_transactions "
            "(id, user_id, kind, amount_dirams, balance_before, balance_after, "
            " actor_id, reason, material_type, created_at) "
            "VALUES (:id, :uid, :kind, :amt, :before, :after, "
            "        :actor, :reason, :mtype, now())"
        ),
        {
            "id": str(uuid.uuid4()),
            "uid": user_id, "kind": kind, "amt": amount, "before": before, "after": after,
            "actor": actor_id, "reason": reason, "mtype": material_type,
        },
    )


async def reserve(user_id: str, material_types: list[str], *, language: str = "Русский") -> Charge:
    if not material_types:
        return Charge(user_id=user_id, items=[])

    if PILOT_FREE_FOR_ALL:
        return Charge(
            user_id=user_id,
            items=[ChargeItem(material_type=t, was_free=True, dirams=0) for t in material_types],
        )

    # Paid from the balance, 1 somoni a material. Taken up front so a
    # teacher cannot start more than they can pay for, and given back by
    # refund() when a generation fails - so in the end only materials that
    # were actually made cost anything.
    charge = Charge(user_id=user_id, items=[])
    async with async_session() as db:
        conn = await db.connection()
        for mtype in material_types:
            after = await _claim_balance(conn, user_id, GENERATION_PRICE_DIRAMS)
            if after is None:
                await db.rollback()
                logger.warning(
                    f"Generation refused for user {user_id}: balance does not cover "
                    f"{len(material_types)} x {GENERATION_PRICE_DIRAMS} dirams"
                )
                raise InsufficientBalance(language)
            await _ledger(conn, user_id=user_id, kind="charge",
                          amount=-GENERATION_PRICE_DIRAMS,
                          before=after + GENERATION_PRICE_DIRAMS, after=after,
                          material_type=mtype, reason="generation")
            charge.items.append(
                ChargeItem(material_type=mtype, was_free=False, dirams=GENERATION_PRICE_DIRAMS)
            )
        await db.commit()

    logger.info(
        f"Reserved {len(charge.items)} generation(s) for user {user_id}: "
        f"{charge.free_count} free, {charge.dirams} dirams"
    )
    return charge


async def refund(charge: Charge, material_types: list[str] | None = None,
                 *, reason: str = "generation failed") -> None:
    if not charge or not charge.items:
        return
    try:
        pending = list(charge.items)
        if material_types is not None:
            wanted = list(material_types)
            pending = []
            for item in charge.items:
                if item.material_type in wanted:
                    wanted.remove(item.material_type)
                    pending.append(item)
        if not pending:
            return

        async with async_session() as db:
            conn = await db.connection()
            for item in pending:
                if item.was_free:
                    column = FREE_SLOT_COLUMN.get(item.material_type)
                    if column is not None:
                        await conn.execute(
                            text(f"UPDATE users SET {column} = GREATEST({column} - 1, 0) "
                                 f"WHERE id = :uid"),
                            {"uid": charge.user_id},
                        )
                    balance = (await conn.execute(
                        text("SELECT balance_dirams FROM users WHERE id = :uid"),
                        {"uid": charge.user_id},
                    )).scalar() or 0
                    await _ledger(conn, user_id=charge.user_id, kind="refund", amount=0,
                                  before=balance, after=balance,
                                  material_type=item.material_type, reason=reason)
                    continue
                after = (await conn.execute(
                    text(
                        "UPDATE users SET balance_dirams = balance_dirams + :amt "
                        "WHERE id = :uid RETURNING balance_dirams"
                    ),
                    {"uid": charge.user_id, "amt": item.dirams},
                )).scalar()
                if after is None:
                    continue
                await _ledger(conn, user_id=charge.user_id, kind="refund", amount=item.dirams,
                              before=after - item.dirams, after=after,
                              material_type=item.material_type, reason=reason)
            await db.commit()
        # Given back once: a later refund() of the same charge skips these.
        given = {id(item) for item in pending}
        charge.items = [item for item in charge.items if id(item) not in given]
        logger.info(f"Refunded {len(pending)} generation(s) to user {charge.user_id}: {reason}")
    except Exception as e:
        logger.error(
            f"REFUND FAILED for user {charge.user_id} ({reason}): {e}. "
            f"Items: {[(i.material_type, i.dirams) for i in charge.items]}",
            exc_info=True,
        )


async def current_balance(user_id: str) -> int:
    async with async_session() as db:
        return (await db.execute(
            text("SELECT balance_dirams FROM users WHERE id = :uid"), {"uid": user_id}
        )).scalar() or 0


async def quote(user_id: str, count: int,
                material_types: list[str] | None = None) -> dict:
    columns = ", ".join(FREE_SLOT_COLUMN.values())
    async with async_session() as db:
        row = (await db.execute(
            text(f"SELECT balance_dirams, {columns} FROM users WHERE id = :uid"),
            {"uid": user_id},
        )).first()
    if row is None:
        balance, used = 0, {t: True for t in FREE_SLOT_COLUMN}
    else:
        balance = row[0]
        used = {t: bool(v) for t, v in zip(FREE_SLOT_COLUMN, row[1:])}
    if PILOT_FREE_FOR_ALL:
        return {"count": count, "free_count": count, "paid_count": 0,
                "required_dirams": 0, "balance_dirams": balance, "affordable": True}
    free_count = 0  # no free materials: every one is paid from the balance
    paid_count = count - free_count
    required = paid_count * GENERATION_PRICE_DIRAMS
    return {
        "count": count,
        "free_count": free_count,
        "paid_count": paid_count,
        "required_dirams": required,
        "balance_dirams": balance,
        "affordable": required <= balance,
    }
