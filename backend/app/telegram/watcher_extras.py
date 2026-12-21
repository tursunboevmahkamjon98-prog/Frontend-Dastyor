"""Teacher menu, tariffs, admin tools and broadcast support for the
@Rahnamorahnamobot payment bot (app/telegram/sms_watcher.py).

Kept out of sms_watcher.py so that file stays about one thing, the
payment conversation, while the menu text, the promo maths and the small
audience table live here.

Everything a teacher sees is in Tajik, like the rest of this bot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.database import async_session
from app.logger import get_logger
from app.telegram.texts import currency, fmt_somoni

logger = get_logger(__name__)

LANG = "tg"
BOT_NAME = "sms_watcher"
ADMIN_CONTACT_URL = "https://t.me/mahkamjon9898"
SITE_URL = "https://rahnamo.tj"

# --------------------------------------------------------------------
# Teacher menu
# --------------------------------------------------------------------

T_TOPUP = "💰 Пур кардани баланс"
T_TARIFFS = "🎁 Тарифҳо ва аксия"
T_BALANCE = "💳 Баланси ман"
T_HISTORY = "📜 Пардохтҳои ман"
T_LINK = "🔑 Ворид шудан ба ҳисоб"
T_LINK_OLD = "🔗 Пайваст кардани ҳисоб"  # still on keyboards sent before the rename
T_ADMIN = "💬 Админ"
T_LOGOUT = "🚪 Баромад аз ҳисоб"

TEACHER_COMMANDS = [
    ("start", "Менюи асосӣ"),
    ("pay", "Пур кардани баланс"),
    ("tariffs", "Тарифҳо ва аксияи солинавӣ"),
    ("balance", "Баланси ман"),
    ("history", "Пардохтҳои ман"),
    ("logout", "Баромад аз ҳисоби Rahnamo"),
    ("cancel", "Бекор кардани амал"),
]


def teacher_keyboard(linked: bool) -> dict:
    rows = [
        [{"text": T_TOPUP}, {"text": T_TARIFFS}],
        [{"text": T_BALANCE}, {"text": T_HISTORY}],
        [{"text": T_ADMIN}, {"text": T_LOGOUT}] if linked else [{"text": T_LINK}, {"text": T_ADMIN}],
    ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "is_persistent": True,
        "input_field_placeholder": "Тугмаро интихоб кунед",
    }


def welcome_text(name: str | None) -> str:
    hello = f"Салом, {name}! 👋" if name else "Салом! 👋"
    return (
        f"{hello}\n\n"
        "Ин боти расмии Rahnamo аст. Дар ин ҷо шумо метавонед:\n"
        "• балансатонро бо чек пур кунед,\n"
        "• баланс ва пардохтҳои худро бинед,\n"
        "• тарифҳо ва аксияи солинавиро бинед.\n\n"
        "Тугмаҳои поёнро истифода баред."
    )


LINK_PROMPT = "Барои дидани баланс ва пардохтҳо ба ҳисоби Rahnamo ворид шавед (як маротиба).\n\n"

STATUS_LABEL = {
    "awaiting_receipt": "⏳ Чек интизор аст",
    "pending": "🕐 Дар тафтиш",
    "needs_info": "❓ Маълумоти иловагӣ лозим",
    "approved": "✅ Тасдиқ шуд",
    "rejected": "❌ Рад шуд",
    "cancelled": "🚫 Бекор шуд",
}


def history_text(requests) -> str:
    if not requests:
        return "Ҳоло пардохт надоред."
    lines = ["📜 Пардохтҳои охирин:\n"]
    for r in requests:
        when = r.created_at.astimezone(DUSHANBE).strftime("%d.%m.%Y %H:%M") if r.created_at else "—"
        amount = r.credited_dirams if r.status == "approved" and r.credited_dirams else r.requested_dirams
        lines.append(
            f"{STATUS_LABEL.get(r.status, r.status)} · {fmt_somoni(amount, LANG)} {currency(LANG)}\n"
            f"   {r.public_code} · {when}"
        )
    return "\n".join(lines)


# --------------------------------------------------------------------
# Tariffs and the New Year promo
# --------------------------------------------------------------------

DUSHANBE = timezone(timedelta(hours=5))

# Same three packages as the website's /dashboard/tariffs page.
TARIFFS: list[tuple[int, int, int]] = [
    # (somoni paid, materials, of which bonus)
    (50, 55, 5),
    (100, 110, 10),
    (200, 220, 20),
]

# A fixed date, not "31 December of the current year": the latter would
# quietly restart the promo every 1 January.
PROMO_END = datetime(2026, 12, 31, 23, 59, 59, tzinfo=DUSHANBE)


def promo_active(now: datetime | None = None) -> bool:
    return (now or datetime.now(timezone.utc)) < PROMO_END


def countdown_text(now: datetime | None = None) -> str:
    left = PROMO_END - (now or datetime.now(timezone.utc))
    total_min = max(0, int(left.total_seconds() // 60))
    days, rem = divmod(total_min, 24 * 60)
    hours, minutes = divmod(rem, 60)
    return f"{days} рӯз {hours} соат {minutes} дақиқа"


def tariff_by_somoni(somoni: int) -> tuple[int, int, int] | None:
    return next((t for t in TARIFFS if t[0] == somoni), None)


def tariff_label(somoni: int) -> str:
    t = tariff_by_somoni(somoni)
    if t is None:
        return f"{somoni} сомонӣ"
    paid, materials, bonus = t
    if promo_active():
        return f"{paid} сомонӣ → {materials} мавод (+{bonus} бонус)"
    return f"{paid} сомонӣ → {materials - bonus} мавод"


def tariffs_text(now: datetime | None = None) -> str:
    lines = []
    if promo_active(now):
        lines.append("🎄 Аксияи солинавӣ!")
        lines.append(f"То охири аксия: ⏰ {countdown_text(now)}\n")
    else:
        lines.append("🎁 Тарифҳо\n")
    for paid, _materials, _bonus in TARIFFS:
        lines.append(f"• {tariff_label(paid)}")
    lines.append("\nТарифро интихоб кунед, пулро гузаронед ва чекро ҳамин ҷо фиристед.")
    return "\n".join(lines)


def tariffs_keyboard() -> dict:
    return {"inline_keyboard": [
        [{"text": tariff_label(paid), "callback_data": f"tariff:{paid}"}] for paid, _m, _b in TARIFFS
    ]}


def parse_start_payload(text_body: str) -> str | None:
    """``/start tariff_50`` → ``tariff_50``. Telegram appends the deep-link
    parameter to /start, separated by one space."""
    parts = text_body.strip().split(maxsplit=1)
    if len(parts) == 2 and parts[0] == "/start":
        return parts[1].strip() or None
    return None


def tariff_from_payload(payload: str | None) -> int | None:
    if not payload or not payload.startswith("tariff_"):
        return None
    try:
        somoni = int(payload.removeprefix("tariff_"))
    except ValueError:
        return None
    return somoni if tariff_by_somoni(somoni) else None


# --------------------------------------------------------------------
# Who has talked to this bot (the broadcast audience)
# --------------------------------------------------------------------

async def ensure_audience_table() -> None:
    """Created here as well as in init_db, so the bot works even when it
    starts before an API container that runs the new migration."""
    async with async_session() as db:
        await db.execute(text(
            "CREATE TABLE IF NOT EXISTS telegram_bot_users ("
            " bot VARCHAR(40) NOT NULL,"
            " chat_id BIGINT NOT NULL,"
            " username VARCHAR(64),"
            " first_name VARCHAR(128),"
            " first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),"
            " last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),"
            " blocked BOOLEAN NOT NULL DEFAULT FALSE,"
            " PRIMARY KEY (bot, chat_id))"
        ))
        await db.execute(text(
            "CREATE TABLE IF NOT EXISTS telegram_bot_notified ("
            " bot VARCHAR(40) NOT NULL,"
            " request_id VARCHAR(36) NOT NULL,"
            " sent_at TIMESTAMPTZ NOT NULL DEFAULT now(),"
            " PRIMARY KEY (bot, request_id))"
        ))
        await db.commit()


async def remember_chat(chat_id: int, username: str | None, first_name: str | None) -> None:
    try:
        async with async_session() as db:
            await db.execute(text(
                "INSERT INTO telegram_bot_users (bot, chat_id, username, first_name) "
                "VALUES (:bot, :chat, :u, :f) "
                "ON CONFLICT (bot, chat_id) DO UPDATE SET last_seen_at = now(), "
                " blocked = FALSE, username = EXCLUDED.username, first_name = EXCLUDED.first_name"
            ), {"bot": BOT_NAME, "chat": chat_id, "u": (username or "")[:64] or None,
                "f": (first_name or "")[:128] or None})
            await db.commit()
    except Exception as e:  # never let bookkeeping break a conversation
        logger.warning(f"[{BOT_NAME}] could not remember chat {chat_id}: {e}")


async def audience(exclude: int | None = None) -> list[int]:
    async with async_session() as db:
        rows = (await db.execute(text(
            "SELECT chat_id FROM telegram_bot_users WHERE bot = :bot AND blocked = FALSE "
            "ORDER BY first_seen_at"
        ), {"bot": BOT_NAME})).all()
    return [r[0] for r in rows if r[0] != exclude]


async def mark_blocked(chat_id: int) -> None:
    async with async_session() as db:
        await db.execute(text(
            "UPDATE telegram_bot_users SET blocked = TRUE WHERE bot = :bot AND chat_id = :chat"
        ), {"bot": BOT_NAME, "chat": chat_id})
        await db.commit()


async def new_users_since(since: datetime) -> int:
    async with async_session() as db:
        return (await db.execute(text(
            "SELECT COUNT(*) FROM telegram_bot_users WHERE bot = :bot AND first_seen_at >= :since"
        ), {"bot": BOT_NAME, "since": since})).scalar() or 0


# --------------------------------------------------------------------
# Daily report timing
# --------------------------------------------------------------------

DAILY_REPORT_HOUR = 21  # Dushanbe time
DAILY_REPORT_STATE_KEY = "sms_watcher:daily_report_date"


@dataclass
class DailyDue:
    due: bool
    date_key: str


def daily_report_due(last_sent: str | None, now: datetime | None = None) -> DailyDue:
    local = (now or datetime.now(timezone.utc)).astimezone(DUSHANBE)
    key = local.strftime("%Y-%m-%d")
    return DailyDue(due=local.hour >= DAILY_REPORT_HOUR and last_sent != key, date_key=key)


# --------------------------------------------------------------------
# Admin report (week / month / daily)
# --------------------------------------------------------------------

# Table, label. Every material table has user_id and created_at.
MATERIAL_TABLES = [
    ("konspekts", "конспект"),
    ("lectures", "лексия"),
    ("tests", "тест"),
    ("presentations", "презентатсия"),
    ("practical_tasks", "амалӣ"),
    ("varaqs", "варақ"),
    ("games", "бозӣ"),
]
UNANSWERED_STATUSES = ("pending", "needs_info")


def _somoni(dirams: int) -> str:
    v = (dirams or 0) / 100
    num = f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"
    return num.replace(",", " ") + " сомонӣ"


def ago(when: datetime | None, now: datetime | None = None) -> str:
    """'5 дақиқа' / '3 соат' / '48 рӯз' - whole units, no decimals."""
    if when is None:
        return "—"
    now = now or datetime.now(timezone.utc)
    h = (now - when).total_seconds() / 3600
    if h < 1:
        return f"{max(1, round(h * 60))} дақиқа"
    if h < 24:
        return f"{round(h)} соат"
    return f"{round(h / 24)} рӯз"


async def admin_report(days: int, label: str, now: datetime | None = None) -> str:
    """The admin summary: users, activity, materials, money, and how many
    payments are still waiting for an answer. ``days`` is the period the
    "дар давра" numbers cover; "today" is always since local midnight."""
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(DUSHANBE)
    today = local.replace(hour=0, minute=0, second=0, microsecond=0)
    week = now - timedelta(days=7)
    month = now - timedelta(days=30)
    period = now - timedelta(days=days)
    p = {"today": today, "week": week, "month": month, "period": period,
         "day_ago": now - timedelta(hours=24)}

    async with async_session() as db:
        async def one(sql: str, **extra):
            return (await db.execute(text(sql), {**p, **extra})).one()

        users = await one(
            "SELECT COUNT(*),"
            " COUNT(*) FILTER (WHERE created_at >= :today),"
            " COUNT(*) FILTER (WHERE created_at >= :week),"
            " COUNT(*) FILTER (WHERE created_at >= :month),"
            " COUNT(*) FILTER (WHERE created_at >= :period),"
            " COUNT(*) FILTER (WHERE last_seen_at >= :today),"
            " COUNT(*) FILTER (WHERE last_seen_at >= :week),"
            " COUNT(*) FILTER (WHERE last_seen_at >= :month),"
            " COUNT(*) FILTER (WHERE is_premium) "
            "FROM users"
        )

        materials: list[tuple[str, int, int]] = []
        for table, name in MATERIAL_TABLES:
            try:
                row = await one(
                    f"SELECT COUNT(*) FILTER (WHERE created_at >= :today),"
                    f" COUNT(*) FILTER (WHERE created_at >= :period) FROM {table}"
                )
                materials.append((name, row[0], row[1]))
            except Exception as e:  # a table missing on some deployment
                logger.warning(f"[{BOT_NAME}] report: {table} skipped: {e}")
                await db.rollback()

        money = await one(
            "SELECT COALESCE(SUM(amount_dirams) FILTER (WHERE created_at >= :today), 0),"
            " COALESCE(SUM(amount_dirams) FILTER (WHERE created_at >= :period), 0),"
            " COALESCE(SUM(amount_dirams), 0),"
            " COUNT(DISTINCT user_id) FILTER (WHERE created_at >= :period) "
            "FROM balance_transactions WHERE kind = 'topup'"
        )
        spent = await one(
            "SELECT COALESCE(-SUM(amount_dirams), 0) FROM balance_transactions "
            "WHERE kind = 'charge' AND created_at >= :period"
        )

        decided = await one(
            "SELECT COUNT(*) FILTER (WHERE status = 'approved'),"
            " COUNT(*) FILTER (WHERE status = 'rejected'),"
            " AVG(EXTRACT(EPOCH FROM (decided_at - created_at)) / 3600) "
            "FROM payment_requests WHERE decided_at >= :period"
        )
        waiting_bot = await one(
            "SELECT COUNT(*),"
            " COUNT(*) FILTER (WHERE created_at < :day_ago),"
            " MIN(created_at) "
            "FROM payment_requests WHERE status IN ('pending', 'needs_info')"
        )
        waiting_web = await one(
            "SELECT COUNT(*),"
            " COUNT(*) FILTER (WHERE created_at < :day_ago),"
            " MIN(created_at) "
            "FROM balance_topup_requests WHERE status = 'pending'"
        )
        abandoned = await one(
            "SELECT COUNT(*) FROM payment_requests "
            "WHERE status = 'awaiting_receipt' AND created_at >= :period"
        )
        bot_users = await one(
            "SELECT COUNT(*), COUNT(*) FILTER (WHERE first_seen_at >= :period),"
            " COUNT(*) FILTER (WHERE blocked) "
            "FROM telegram_bot_users WHERE bot = :bot", bot=BOT_NAME,
        )

    total, new_today, new_week, new_month, new_period, act_today, act_week, act_month, premium = users
    act_period = {1: act_today, 7: act_week, 30: act_month}.get(days, act_month)
    waiting = waiting_bot[0] + waiting_web[0]
    oldest = min((d for d in (waiting_bot[2], waiting_web[2]) if d is not None), default=None)
    approved, rejected, _avg = decided
    made_period = sum(m[2] for m in materials)
    span = "имрӯз" if days == 1 else f"{days} рӯз"

    lines = [
        f"📊 {label} ({span}) · {local.strftime('%d.%m %H:%M')}",
        "",
        f"👥 Ҳамаи корбарон: {total}",
        f"➕ Нав: {new_period}",
        f"🟢 Фаъол: {act_period}",
        f"⭐ Премиум: {premium}",
        "",
        f"📝 Мавод сохта шуд: {made_period}",
        f"💰 Даромад: {_somoni(money[1])}",
        "",
    ]
    if waiting:
        lines.append(f"⏳ Ҷавоб надодед: {waiting} пардохт (кӯҳнатаринаш {ago(oldest, now)})")
    else:
        lines.append("✅ Ҳамаи пардохтҳо ҷавоб гирифтанд")
    if approved or rejected:
        lines.append(f"✔️ Тасдиқ: {approved} · ✖️ Рад: {rejected}")
    return "\n".join(lines)


async def unlink_chat(chat_id: int) -> bool:
    """Detach this Telegram chat from its Rahnamo account ("log out").

    The row is deleted rather than marked revoked: chat_id is UNIQUE, and
    a revoked row left behind would only stand in the way of the next
    link. The Rahnamo account itself, its balance and its payments are
    untouched; the chat just stops being able to see them.
    """
    async with async_session() as db:
        result = await db.execute(
            text("DELETE FROM telegram_accounts WHERE chat_id = :c"), {"c": chat_id},
        )
        await db.commit()
        return (result.rowcount or 0) > 0


# --------------------------------------------------------------------
# Review feed: every new payment request reaches the admin here
# --------------------------------------------------------------------

REVIEW_FEED_STATE_KEY = f"{BOT_NAME}:review_feed_since"


@dataclass
class NewRequest:
    id: str
    public_code: str
    full_name: str
    short_id: str | None
    phone: str | None
    requested_dirams: int
    receipt_path: str | None
    receipt_mime: str | None
    ocr_amount_dirams: int | None
    ocr_sender: str | None
    ocr_recipient: str | None
    chat_id: int
    created_at: datetime


async def claim_notification(request_id: str) -> bool:
    """Record that the admin card for this request is being sent. False
    when it already was - the bot's own flow and the feed loop below can
    both reach the same request, and the admin must get it once."""
    async with async_session() as db:
        result = await db.execute(text(
            "INSERT INTO telegram_bot_notified (bot, request_id) VALUES (:b, :r) "
            "ON CONFLICT DO NOTHING"
        ), {"b": BOT_NAME, "r": request_id})
        await db.commit()
        return (result.rowcount or 0) > 0


async def requests_to_announce(limit: int = 10) -> list[NewRequest]:
    """Requests with a receipt, waiting for a decision, that the admin has
    not been shown yet - from the website, the other bot, anywhere.

    Only requests newer than the first time this ran are considered, so
    switching the feed on does not flood the admin with the backlog; that
    backlog is what the "📥 Дар интизор" button is for."""
    since = await _feed_since()
    async with async_session() as db:
        rows = (await db.execute(text(
            "SELECT pr.id, pr.public_code, u.full_name, u.short_id, u.phone,"
            "       pr.requested_dirams, pr.receipt_path, pr.receipt_mime,"
            "       pr.ocr_amount_dirams, pr.ocr_sender, pr.ocr_recipient,"
            "       pr.chat_id, pr.created_at "
            "FROM payment_requests pr JOIN users u ON u.id = pr.user_id "
            "WHERE pr.status IN ('pending', 'needs_info') AND pr.created_at >= :since "
            "  AND NOT EXISTS (SELECT 1 FROM telegram_bot_notified n "
            "                  WHERE n.bot = :b AND n.request_id = pr.id) "
            "ORDER BY pr.created_at LIMIT :lim"
        ), {"since": since, "b": BOT_NAME, "lim": limit})).all()
    return [NewRequest(*row) for row in rows]


async def _feed_since() -> datetime:
    from app.telegram import service
    raw = await service.get_state(REVIEW_FEED_STATE_KEY)
    if raw:
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            pass
    now = datetime.now(timezone.utc)
    await service.set_state(REVIEW_FEED_STATE_KEY, now.isoformat())
    return now


def request_caption(r: NewRequest) -> str:
    source = "бот" if r.chat_id else "сомона"
    lines = [
        f"🔔 Дархости нав ({source}): {r.public_code}",
        f"👤 {r.full_name} (#{r.short_id or '—'})",
    ]
    if r.phone:
        lines.append(f"📞 {r.phone}")
    lines.append(f"💰 {_somoni(r.requested_dirams)}")
    if r.ocr_recipient or r.ocr_sender:
        lines.append(f"🏦 {r.ocr_recipient or '—'} · {r.ocr_sender or '—'}")
    if r.ocr_amount_dirams is not None and r.ocr_amount_dirams != r.requested_dirams:
        lines.append(f"⚠️ Дар чек: {_somoni(r.ocr_amount_dirams)}")
    return "\n".join(lines)


async def reference_clash(request_id: str) -> tuple[str | None, str | None]:
    """This request's bank reference and the approved request that already
    carries it."""
    async with async_session() as db:
        row = (await db.execute(text(
            "SELECT pr.ocr_reference, ("
            "  SELECT o.public_code FROM payment_requests o "
            "  WHERE o.reference_normalized = pr.reference_normalized "
            "    AND o.id <> pr.id AND o.status = 'approved' LIMIT 1) "
            "FROM payment_requests pr WHERE pr.id = :id"
        ), {"id": request_id})).first()
    return (row[0], row[1]) if row else (None, None)


async def forget_reference(request_id: str, admin_telegram_id: int | None) -> None:
    """Admin override for a reference clash: clear this pending request's
    reference so it can be approved. Recorded in the audit log."""
    import json as _json
    import uuid as _uuid
    async with async_session() as db:
        old = (await db.execute(text(
            "UPDATE payment_requests SET reference_normalized = NULL, updated_at = now() "
            "WHERE id = :id AND status IN ('pending', 'needs_info') "
            "RETURNING ocr_reference"
        ), {"id": request_id})).scalar()
        await db.execute(text(
            "INSERT INTO payment_audit_log (id, payment_request_id, event, actor_kind, "
            " actor_telegram_id, detail, created_at) "
            "VALUES (:id, :rid, 'reference_override', 'admin', :tg, :detail, now())"
        ), {"id": str(_uuid.uuid4()), "rid": request_id, "tg": admin_telegram_id,
            "detail": _json.dumps({"reference": old}, ensure_ascii=False)})
        await db.commit()
