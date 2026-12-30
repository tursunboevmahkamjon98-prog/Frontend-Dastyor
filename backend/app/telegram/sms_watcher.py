"""A small bot that watches one trusted person's forwarded bank SMS.

One person (TELEGRAM_SMS_WATCHER_TRUSTED_ID) forwards their phone's own
bank SMS ("5500 dirams received...") to this bot as a DM. The bot never
guesses at a stranger's say-so: every other sender is ignored outright,
since that id is the only thing standing between "forwarded bank SMS"
and "a stranger types a message that credits their own fake top-up".

Matching is deliberately conservative. A forwarded SMS only auto-credits
a request when exactly one pending request was created within the match
window AND its requested amount is close to what the bank reported. Zero
matches or more than one both fall back to a plain reply telling the
trusted sender to check the admin review queue by hand — this bot only
ever narrows that queue, never bypasses the human review it already has.

Also answers /stats_week and /stats_month with a short report: how many
web top-up requests were approved/rejected/still pending in that window,
how much was credited, and how many users are active right now (reusing
``users.last_seen_at``, already throttled-updated by every authenticated
request — see app/auth.py's ``_touch_last_seen``).
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import signal
import uuid
from datetime import datetime, timedelta, timezone

from PIL import Image
from sqlalchemy import text

from app.database import async_session
from app.logger import get_logger
from app.telegram import service, topup
from app.telegram import watcher_extras as wx
from app.telegram.api import TelegramApiError, TelegramClient, TelegramTransportError
from app.telegram.config import get_telegram_settings
from app.telegram.material_library import CB as CB_LIBRARY, MaterialLibrary
from app.telegram.material_maker import CB as CB_MAKE, MaterialMaker
from app.telegram.ocr import (
    ReceiptScan, cross_check, extract_amount, extract_datetime_text, scan_receipt,
)

# Past this the receipt goes to the admin unread rather than keep the
# teacher waiting; the admin reviews the photo in any case.
OCR_LIMIT_SECONDS = 20         # past this the receipt goes to the admin unread
REVIEW_FEED_SECONDS = 5        # how often new website requests are looked for


from app.telegram.texts import currency, fmt_somoni

logger = get_logger(__name__)

BOT_NAME = "sms_watcher"
LANG = "tg"

LABEL_WEEK = "📊 Ҳафтагӣ"
LABEL_MONTH = "📊 Моҳона"
LABEL_TOPUP = "💰 Пур кардан"
LABEL_PENDING = "📥 Дар интизор"
LABEL_SEARCH = "🔎 Ҷустуҷӯи корбар"
LABEL_BROADCAST = "📣 Паём ба ҳама"

KEYBOARD = {
    "keyboard": [
        [{"text": LABEL_WEEK}, {"text": LABEL_MONTH}],
        [{"text": LABEL_TOPUP}, {"text": LABEL_PENDING}],
        [{"text": LABEL_SEARCH}, {"text": LABEL_BROADCAST}],
        [{"text": wx.T_CREATE}, {"text": wx.T_MATERIALS}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Матни SMS-и бонкро фиристед ё тугмаро пахш кунед",
}

MENU_LABELS = {
    LABEL_WEEK, LABEL_MONTH, LABEL_TOPUP, LABEL_PENDING, LABEL_SEARCH, LABEL_BROADCAST,
    wx.T_CREATE, wx.T_MATERIALS, wx.T_TOPUP, wx.T_TARIFFS, wx.T_BALANCE, wx.T_HISTORY, wx.T_LINK, wx.T_LINK_OLD, wx.T_ADMIN, wx.T_LOGOUT,
}

CB_CREDIT_OK = "swcredit:ok"
CB_CREDIT_NO = "swcredit:no"
CB_PAY_OK = "swpay:ok"
CB_PAY_NO = "swpay:no"
CB_PAY_FORCE = "swpay:force"
CB_BROADCAST_OK = "swbc:ok"
CB_BROADCAST_NO = "swbc:no"
CB_USER_TOPUP = "swuser:topup"

_RECEIPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "receipts")
_RECEIPT_MAX_DIM = 2000
_SITE_BASE_URL = "https://rahnamo.tj"


def _save_receipt_image(raw: bytes) -> str | None:
    """Same re-encode-to-PNG policy as the web upload path (billing.py's
    _save_receipt): a corrupt or disguised non-image file fails here with
    None instead of landing on disk at all."""
    try:
        os.makedirs(_RECEIPTS_DIR, exist_ok=True)
        img = Image.open(io.BytesIO(raw))
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            flat = Image.new("RGB", img.size, (255, 255, 255))
            flat.paste(img, mask=img.split()[-1])
            img = flat
        else:
            img = img.convert("RGB")
        img.thumbnail((_RECEIPT_MAX_DIM, _RECEIPT_MAX_DIM), Image.LANCZOS)
        filename = f"{uuid.uuid4().hex}.png"
        img.save(os.path.join(_RECEIPTS_DIR, filename), "PNG")
        return f"/uploads/receipts/{filename}"
    except Exception as e:
        logger.warning(f"[sms_watcher] receipt image save failed: {e}")
        return None


def _save_receipt_pdf(raw: bytes) -> str:
    os.makedirs(_RECEIPTS_DIR, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.pdf"
    with open(os.path.join(_RECEIPTS_DIR, filename), "wb") as out:
        out.write(raw)
    return f"/uploads/receipts/{filename}"


async def _find_match(amount_dirams: int, window_hours: int, tolerance_dirams: int):
    """Returns the single matching pending request, or None if 0 or 2+ match."""
    since = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    async with async_session() as db:
        rows = (await db.execute(
            text(
                "SELECT id, public_code, user_id, requested_dirams, created_at "
                "FROM payment_requests "
                "WHERE status IN ('pending', 'needs_info') AND created_at >= :since"
            ),
            {"since": since},
        )).all()

    candidates = []
    for row in rows:
        requested = row.requested_dirams
        tolerance = max(tolerance_dirams, round(requested * 0.15))
        if abs(requested - amount_dirams) <= tolerance:
            candidates.append(row)

    if len(candidates) == 1:
        return candidates[0]
    return None


async def _online_users_count() -> int:
    since = datetime.now(timezone.utc) - timedelta(minutes=15)
    async with async_session() as db:
        result = await db.execute(
            text("SELECT COUNT(*) FROM users WHERE last_seen_at >= :since"),
            {"since": since},
        )
        return result.scalar() or 0


async def _period_stats_text(days: int, label: str) -> str:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    async with async_session() as db:
        rows = (await db.execute(
            text(
                "SELECT status, COUNT(*), COALESCE(SUM(credited_dirams), 0) "
                "FROM payment_requests WHERE created_at >= :since "
                "GROUP BY status"
            ),
            {"since": since},
        )).all()

    by_status = {status: (count, credited) for status, count, credited in rows}
    approved_count, approved_dirams = by_status.get("approved", (0, 0))
    rejected_count, _ = by_status.get("rejected", (0, 0))
    pending_count, _ = by_status.get("pending", (0, 0))
    needs_info_count, _ = by_status.get("needs_info", (0, 0))
    awaiting_count, _ = by_status.get("awaiting_receipt", (0, 0))
    total = sum(count for count, _ in by_status.values())
    online = await _online_users_count()

    cur = currency(LANG)
    return (
        f"📊 {label}\n\n"
        f"Ҳамагӣ дархостҳо: {total}\n"
        f"✅ Тасдиқшуда: {approved_count} ({fmt_somoni(approved_dirams, LANG)} {cur})\n"
        f"❌ Рад шуда: {rejected_count}\n"
        f"⏳ Дар интизорӣ: {pending_count + needs_info_count + awaiting_count}\n\n"
        f"🟢 Ҳозир фаъол: {online} корбар"
    )


async def process_forwarded_sms(text_body: str) -> str:
    amount_dirams, _currency = extract_amount(text_body)
    if amount_dirams is None:
        return "Маблағро аз матн ёфта натавонистам. Лутфан дастӣ тафтиш кунед."

    settings = get_telegram_settings()
    match = await _find_match(
        amount_dirams,
        settings.TELEGRAM_SMS_MATCH_WINDOW_HOURS,
        settings.TELEGRAM_SMS_MATCH_TOLERANCE_DIRAMS,
    )
    found_at_text = extract_datetime_text(text_body) or "—"

    if match is None:
        return (
            f"🔎 Барои {fmt_somoni(amount_dirams, LANG)} {currency(LANG)} ягон дархости аниқ ёфт нашуд "
            f"(ё тамоман нест, ё якчанд дархост мос омад).\n"
            f"Сана/вақти дар SMS: {found_at_text}\n"
            "Лутфан дар навбати маъмур дастӣ тафтиш кунед."
        )

    override = None
    reason = None
    if match.requested_dirams != amount_dirams:
        override = amount_dirams
        reason = f"Худкор аз рӯи SMS-и бонк: дархостшуда {match.requested_dirams}, воқеӣ {amount_dirams} дирам"

    result = await service.approve_payment(
        match.id,
        settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID,
        amount_override_dirams=override,
        correction_reason=reason,
    )

    if result.outcome == "applied":
        note = "" if override is None else f" (дархостшуда {fmt_somoni(match.requested_dirams, LANG)} буд)"
        return (
            f"✅ {match.public_code} худкор тасдиқ шуд: "
            f"{fmt_somoni(result.credited_dirams, LANG)} {currency(LANG)} ба баланс гузашт{note}."
        )
    if result.outcome == "already_decided":
        return f"ℹ️ {match.public_code} аллакай ҳал шудааст, ҳеҷ чиз накардам."
    return f"⚠️ {match.public_code} барои худкор тасдиқ муваффақ нашуд ({result.outcome}). Дастӣ тафтиш кунед."


class SmsWatcherBot:
    def __init__(self):
        settings = get_telegram_settings()
        self.settings = settings
        self.client = TelegramClient(token=settings.TELEGRAM_SMS_WATCHER_BOT_TOKEN)
        self._stopping = asyncio.Event()
        # Per-chat manual top-up conversation position. There is only ever
        # one trusted chat talking to this bot, but keyed by chat_id anyway
        # so a stale reply from an old chat can never bleed into a new one.
        self._topup: dict[int, dict] = {}
        # Idempotency-keyed staged credits, same shape/purpose as the admin
        # bot's _staged_topups: the confirm button carries this key, so a
        # double tap or a redelivered update can only ever apply it once.
        self._staged: dict[str, dict] = {}
        # Per-chat self-serve top-up conversation position (any ordinary
        # user, not just the trusted sender). Separate from self._topup,
        # which is the trusted admin's "credit someone else" flow.
        self._selftopup: dict[int, dict] = {}
        # Teacher linking their Rahnamo account (phone, then password).
        self._link: dict[int, dict] = {}
        # Trusted admin waiting to type a search query or a broadcast text.
        self._admin_mode: dict[int, dict] = {}
        # Broadcast texts waiting for the admin's confirm tap, by key.
        self._broadcasts: dict[str, str] = {}
        # "Make a material" conversation and its running generations.
        self.maker = MaterialMaker(self)
        self.library = MaterialLibrary(self.maker)

    def request_stop(self) -> None:
        self._stopping.set()

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stopping.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass

    def _reset_topup(self, chat_id: int) -> None:
        self._topup.pop(chat_id, None)

    async def _resolve_topup_user(self, chat_id: int, body: str):
        """Same policy as the admin bot: exact id/phone wins outright, a
        name match that is ambiguous is shown as a list, never auto-picked —
        crediting the wrong person is the one mistake this must not allow."""
        found = await topup.find_user(body)
        if found is not None:
            return found

        candidates = await topup.search_users(body)
        if len(candidates) == 1:
            return candidates[0]
        if candidates:
            lines = "\n".join(
                f"#{c.short_id or '—'} · {c.full_name} ({fmt_somoni(c.balance_dirams, LANG)} {currency(LANG)})"
                for c in candidates
            )
            await self.client.send_message(
                chat_id,
                f"Якчанд корбар ёфт шуд, аниқтар нависед (ID):\n{lines}",
                reply_markup=KEYBOARD,
            )
            return None

        await self.client.send_message(
            chat_id, f"«{body}» бо ин ном/рақам корбар ёфт нашуд.", reply_markup=KEYBOARD
        )
        return None

    async def _handle_topup_step(self, chat_id: int, body: str) -> None:
        state = self._topup.get(chat_id)
        if state is None:
            return
        stripped = body.strip()
        if stripped.lower() in ("/cancel", "бекор", "cancel"):
            self._reset_topup(chat_id)
            await self.client.send_message(chat_id, "Бекор карда шуд.", reply_markup=KEYBOARD)
            return

        if state["stage"] == "user":
            found = await self._resolve_topup_user(chat_id, stripped)
            if found is None:
                return
            state["user"] = found
            state["stage"] = "amount"
            await self.client.send_message(
                chat_id,
                f"Корбар: {found.full_name} (#{found.short_id or '—'})\n"
                f"Баланси ҳозира: {fmt_somoni(found.balance_dirams, LANG)} {currency(LANG)}\n\n"
                "Чанд сомонӣ гузаронам? (рақам нависед)",
                reply_markup=KEYBOARD,
            )
            return

        if state["stage"] == "amount":
            check = topup.validate_amount(stripped)
            if not check.ok:
                problem = {
                    "not_a_number": "Ин рақам нест. Масалан: 50",
                    "not_positive": "Маблағ бояд аз сифр зиёд бошад.",
                    "too_large": "Маблағ хеле калон аст.",
                }.get(check.problem, "Нодуруст.")
                await self.client.send_message(chat_id, problem, reply_markup=KEYBOARD)
                return
            state["dirams"] = check.dirams
            await self._show_topup_confirmation(chat_id)
            return

    async def _show_topup_confirmation(self, chat_id: int) -> None:
        state = self._topup.get(chat_id)
        if state is None:
            return
        user = await topup.find_user(state["user"].user_id)
        if user is None:
            self._reset_topup(chat_id)
            await self.client.send_message(chat_id, "Корбар дигар мавҷуд нест.", reply_markup=KEYBOARD)
            return

        warning = await topup.double_credit_warning(user.user_id)
        key = topup.new_idempotency_key()
        self._staged[key] = {"chat_id": chat_id, "user_id": user.user_id, "dirams": state["dirams"]}
        state["stage"] = "confirm"

        body = (
            f"{warning + chr(10) + chr(10) if warning else ''}"
            f"Тасдиқ кунед:\n"
            f"Корбар: {user.full_name} (#{user.short_id or '—'})\n"
            f"Ҳозир: {fmt_somoni(user.balance_dirams, LANG)} {currency(LANG)}\n"
            f"Илова: +{fmt_somoni(state['dirams'], LANG)} {currency(LANG)}\n"
            f"Баъд: {fmt_somoni(user.balance_dirams + state['dirams'], LANG)} {currency(LANG)}"
        )
        await self.client.send_message(chat_id, body, reply_markup={
            "inline_keyboard": [[
                {"text": "✅ Тасдиқ", "callback_data": f"{CB_CREDIT_OK}:{key}"},
                {"text": "❌ Бекор", "callback_data": f"{CB_CREDIT_NO}:{key}"},
            ]],
        })

    async def _do_credit(self, callback_id: str | None, key: str, chat_id: int) -> None:
        staged = self._staged.pop(key, None)
        if staged is None:
            done = await topup.find_by_idempotency_key(key)
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            if done is not None:
                await self.client.send_message(
                    chat_id,
                    f"Аллакай иҷро шудааст ({done.operation_code}): "
                    f"{fmt_somoni(done.credited_dirams, LANG)} {currency(LANG)}",
                    reply_markup=KEYBOARD,
                )
            else:
                await self.client.send_message(chat_id, "Мӯҳлати ин дархост гузаштааст.", reply_markup=KEYBOARD)
            return

        self._reset_topup(chat_id)
        result = await topup.credit_user(
            staged["user_id"], staged["dirams"], self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID, key,
            note="sms_watcher: дастӣ пур карда шуд",
        )
        await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})

        if result.outcome != "applied":
            await self.client.send_message(chat_id, f"Хато: {result.outcome}", reply_markup=KEYBOARD)
            return
        user = await topup.find_user(staged["user_id"])
        await self.client.send_message(
            chat_id,
            f"✅ Иҷро шуд ({result.operation_code}): {user.full_name if user else '—'}'ро "
            f"{fmt_somoni(result.credited_dirams, LANG)} {currency(LANG)} пур кардам. "
            f"Баланс: {fmt_somoni(result.balance_before, LANG)} → {fmt_somoni(result.balance_after, LANG)} {currency(LANG)}",
            reply_markup=KEYBOARD,
        )

    # -- self-serve top-up: any ordinary teacher, not just the trusted id --

    async def _start_self_topup(self, chat_id: int, preset_somoni: int | None = None) -> None:
        """Start the teacher's top-up. A linked chat skips the "who are you"
        step; a tariff (from the menu or a website deep link) skips the
        amount step."""
        state: dict = {"stage": "id"}
        if preset_somoni is not None:
            state["preset_dirams"] = preset_somoni * 100
            state["tariff"] = preset_somoni
        self._selftopup[chat_id] = state

        account = await service.account_for_chat(chat_id)
        found = await topup.find_user(account.user_id) if account else None
        if found is not None:
            state["user"] = found
            await self._after_user_known(chat_id)
            return

        # Not logged in. This used to ask only for a phone number, greet
        # the teacher by name and take the receipt - which looked exactly
        # like logging in, so the next "Баланси ман" saying "log in first"
        # read as the bot forgetting them. One way in now: phone +
        # password, which keeps the chat logged in for everything after.
        self._selftopup.pop(chat_id, None)
        await self._start_link(
            chat_id, then_topup=preset_somoni,
            intro="Барои пур кардани баланс аввал ба ҳисоби Rahnamo ворид шавед (як маротиба).\n\n",
        )
        return

        intro = f"Тариф: {wx.tariff_label(preset_somoni)}\n\n" if preset_somoni else ""
        await self.client.send_message(
            chat_id,
            intro + "Рақами телефонатонро, ки бо он дар Rahnamo сабти ном кардаед, нависед "
            "(масалан: 928415552). Ё Rahnamo ID-и худро (масалан #123456).\n\nБекор кардан: /cancel",
        )

    async def _pay_instructions_block(self) -> str:
        try:
            info = (await service.get_pay_instructions() or "").strip()
        except Exception as e:
            logger.warning(f"[sms_watcher] could not read pay instructions: {e}")
            info = ""
        return f"\n\nМаълумот барои пардохт:\n{info}" if info else ""

    async def _after_user_known(self, chat_id: int) -> None:
        state = self._selftopup.get(chat_id)
        if state is None:
            return
        found = state["user"]
        hello = (
            f"Хуш омадед, {found.full_name}! Ҳозирги баланс: "
            f"{fmt_somoni(found.balance_dirams, LANG)} {currency(LANG)}."
        )
        if state.get("preset_dirams"):
            state["declared_dirams"] = state["preset_dirams"]
            state["stage"] = "receipt"
            await self.client.send_message(
                chat_id,
                f"{hello}\n\nТариф: {wx.tariff_label(state['tariff'])}\n"
                f"Маблағ: {fmt_somoni(state['preset_dirams'], LANG)} {currency(LANG)}"
                + await self._pay_instructions_block()
                + "\n\nПас аз гузаронидан, чекро (расм ё PDF) ҳамин ҷо фиристед.",
            )
            return
        state["stage"] = "amount"
        await self.client.send_message(chat_id, f"{hello}\n\nЧанд сомонӣ гузоштед? (рақам нависед)")

    async def handle_self_topup_message(self, chat_id: int, message: dict) -> bool:
        """Returns True if this message belonged to an in-progress self-topup
        conversation (handled here), False if the caller should fall through
        to its normal handling."""
        state = self._selftopup.get(chat_id)
        if state is None:
            return False

        text_body = (message.get("text") or "").strip()
        if text_body.lower() in ("/cancel", "бекор", "cancel"):
            self._selftopup.pop(chat_id, None)
            await self.client.send_message(chat_id, "Бекор карда шуд.")
            return True

        stage = state["stage"]

        if stage == "id":
            if not text_body:
                return True
            found = await topup.find_user(text_body)
            if found is None:
                await self.client.send_message(
                    chat_id, f"«{text_body}» бо ин маълумот корбар ёфт нашуд. Дубора нависед, ё /cancel."
                )
                return True
            state["user"] = found
            await self._after_user_known(chat_id)
            return True

        if stage == "amount":
            check = topup.validate_amount(text_body)
            if not check.ok:
                problem = {
                    "not_a_number": "Ин рақам нест. Масалан: 50",
                    "not_positive": "Маблағ бояд аз сифр зиёд бошад.",
                    "too_large": "Маблағ хеле калон аст.",
                }.get(check.problem, "Нодуруст.")
                await self.client.send_message(chat_id, problem)
                return True
            state["declared_dirams"] = check.dirams
            state["stage"] = "receipt"
            await self.client.send_message(
                chat_id,
                "Хуб." + await self._pay_instructions_block()
                + "\n\nАкнун чеки интиқолро (расм ё PDF) фиристед.",
            )
            return True

        if stage in ("unread", "mismatch") and (message.get("photo") or message.get("document")):
            state["stage"] = stage = "receipt"  # a fresh receipt replaces the doubtful one

        if stage == "receipt":
            photo_list = message.get("photo")
            document = message.get("document")
            file_id = None
            mime = "image/jpeg"
            if photo_list:
                file_id = photo_list[-1].get("file_id")
            elif document:
                file_id = document.get("file_id")
                mime = document.get("mime_type") or mime
            if not file_id:
                await self.client.send_message(
                    chat_id, "📎 Лутфан скриншоти чекро ҳамчун расм (ё PDF) фиристед.\nБекор кардан: /cancel",
                )
                return True
            if state.get("busy"):
                return True  # the previous receipt is still being checked
            state["busy"] = True
            try:
                await self._check_receipt(chat_id, state, file_id, mime)
            finally:
                state["busy"] = False
            return True

        return True

    async def _progress(self, chat_id: int, text_: str, message_id: int | None = None) -> int | None:
        """Send a status line, or replace the previous one in place."""
        if message_id:
            try:
                await self.client.call("editMessageText", {
                    "chat_id": chat_id, "message_id": message_id, "text": text_,
                })
                return message_id
            except Exception:
                pass
        sent = await self.client.send_message(chat_id, text_)
        return (sent or {}).get("message_id")

    async def _check_receipt(self, chat_id: int, state: dict, file_id: str, mime: str) -> None:
        """Download, check and - if it holds up - submit one receipt.

        Everything happens here, in order, before the teacher is told the
        receipt was accepted: an earlier version answered first and did the
        rest in the background, where a second tap could cancel the request
        under it and the admin never got the card."""
        progress = await self._progress(chat_id, "⏳ Чек тафтиш мешавад…")
        try:
            info = await self.client.get_file(file_id)
            file_path = info.get("file_path")
            if not file_path:
                raise RuntimeError("no file_path from Telegram")
            raw = await self.client.download_file(
                file_path, max_bytes=self.settings.TELEGRAM_MAX_RECEIPT_BYTES
            )
        except Exception as e:
            logger.warning(f"[sms_watcher] receipt download failed: {e}")
            await self._progress(chat_id, "❌ Чекро боргирӣ карда натавонистам. Лутфан дубора фиристед.", progress)
            return

        if mime not in self.settings.allowed_receipt_mimes:
            await self._progress(chat_id, "❌ Ин формат қабул намешавад. Скриншот (JPG/PNG) ё PDF фиристед.", progress)
            return

        receipt_hash = hashlib.sha256(raw).hexdigest()
        duplicate = await service.find_duplicate_receipt_hash(receipt_hash, "")
        if duplicate:
            await self._progress(
                chat_id,
                f"❌ Ин чек аллакай фиристода шуда буд ({duplicate}).\n"
                "Агар пардохти нав кардед, чеки навро фиристед.",
                progress,
            )
            return

        declared = state["declared_dirams"]
        try:
            scan = await asyncio.wait_for(
                asyncio.to_thread(scan_receipt, raw, mime), timeout=OCR_LIMIT_SECONDS,
            )
        except Exception as e:
            logger.warning(f"[sms_watcher] receipt OCR skipped: {type(e).__name__}: {e}")
            scan = ReceiptScan(engine="timeout")
            scan.add_warning("ocr_unavailable")
        cross_check(scan, requested_dirams=declared)
        state.update(scan=scan, raw=raw, mime=mime, receipt_hash=receipt_hash, progress=progress)

        ocr_ran = scan.engine not in ("timeout", "unavailable") and not scan.engine.endswith("-error")
        if ocr_ran and scan.amount_dirams is None:
            # Nothing that looks like a payment amount: a blurry shot, a
            # cropped one, or not a receipt at all. The teacher can resend,
            # or send it to the admin as it is.
            await self._progress(chat_id, "⚠️ Дар расм маблағи пардохт ёфт нашуд.", progress)
            await self.client.send_message(
                chat_id,
                "Скриншоти пурраи чекро фиристед, ки дар он маблағ, сана ва рақами амалиёт "
                "намоён бошад.\n\nЁ агар мутмаин ҳастед, ки чек дуруст аст:",
                reply_markup={"inline_keyboard": [[
                    {"text": "📨 Ба админ фиристед", "callback_data": "selftopup:force"},
                    {"text": "❌ Бекор", "callback_data": "selftopup:mismatch_no"},
                ]]},
            )
            state["stage"] = "unread"
            return

        if scan.amount_dirams is not None and scan.amount_dirams != declared:
            state["ocr_amount"] = scan.amount_dirams
            state["stage"] = "mismatch"
            await self._progress(
                chat_id,
                f"⚠️ Шумо {wx._somoni(declared)} интихоб кардед, "
                f"лекин дар чек {wx._somoni(scan.amount_dirams)} навишта шудааст.",
                progress,
            )
            rows = [[{"text": f"✅ {wx._somoni(scan.amount_dirams)} пур кунед",
                      "callback_data": "selftopup:mismatch_yes"}]]
            if scan.amount_dirams > declared:
                # Paid more than chosen: the teacher may still want only the
                # amount they picked. Cancelling must not mean losing money,
                # so this sends the chosen amount and the admin settles the
                # rest with them.
                rows.append([{"text": f"📨 Танҳо {wx._somoni(declared)} пур кунед",
                              "callback_data": "selftopup:mismatch_mine"}])
            rows.append([{"text": "❌ Бекор", "callback_data": "selftopup:mismatch_no"}])
            await self.client.send_message(
                chat_id, "Чӣ кор кунем?", reply_markup={"inline_keyboard": rows},
            )
            return

        await self._submit_receipt(chat_id, declared)

    async def _submit_receipt(self, chat_id: int, dirams: int, leftover: int = 0) -> None:
        """Create the request, store the receipt, move it to "pending" and
        put it in front of the admin - then, and only then, tell the
        teacher. Any failure is reported to both sides instead of being
        swallowed."""
        state = self._selftopup.pop(chat_id, None)
        if state is None:
            return
        user = state["user"]
        scan, raw, mime = state["scan"], state["raw"], state["mime"]
        if state.get("tariff") and state["tariff"] * 100 != dirams:
            state.pop("tariff")  # the teacher paid another amount than the tariff
        progress = state.get("progress")
        request = None
        try:
            request = await service.create_payment_request(user.user_id, chat_id, dirams)
            receipt_path = await asyncio.to_thread(
                _save_receipt_pdf if mime == "application/pdf" else _save_receipt_image, raw,
            )
            public_file = f"{_SITE_BASE_URL}{receipt_path}" if receipt_path else "telegram-receipt"
            await service.attach_receipt(
                request.id, file_id=public_file, mime=mime, size_bytes=len(raw),
                scan=scan, stored_path=receipt_path, receipt_hash=state["receipt_hash"],
            )
            await wx.claim_notification(request.id)
        except Exception as e:
            logger.error(f"[sms_watcher] receipt submit failed: {type(e).__name__}: {e}")
            await self._progress(
                chat_id, "⚠️ Хатогии техникӣ рӯй дод. Чек ба админ фиристода шуд, ӯ бо шумо тамос мегирад.",
                progress,
            )
            await self._send_admin_receipt(
                raw, mime,
                f"⚠️ Чек қабул нашуд (хато: {type(e).__name__})\n"
                f"👤 {user.full_name} (#{user.short_id or '—'})\n💰 {wx._somoni(dirams)}\n"
                "Лутфан дастӣ санҷед.",
                None,
            )
            return

        read = (f"📄 Дар чек: {wx._somoni(scan.amount_dirams)} ✅"
                if scan.amount_dirams is not None else "📄 Маблағ аз чек хонда нашуд")
        caption = (
            f"🔔 Дархости нав: {request.public_code}\n"
            f"👤 {user.full_name} (#{user.short_id or '—'})\n"
            f"💰 {wx._somoni(dirams)}"
            + (f"\n🎁 Тариф: {wx.tariff_label(state['tariff'])}" if state.get("tariff") else "")
            + f"\n{read}"
            + (f"\n🏦 {scan.recipient}" if scan.recipient else "")
            + (f"\n🕒 {scan.paid_at_text}" if scan.paid_at_text else "")
            + (f"\n🔢 № амалиёт: {scan.reference}" if scan.reference else "")
            + ("\n⚠️ Рақами амалиёт дар дархости дигар ҳам ҳаст!" if "reference_duplicate" in scan.warnings else "")
            + ("\n⚠️ Ин чек қаблан фиристода шуда буд!" if "receipt_duplicate" in scan.warnings else "")
            + (f"\n\n⚠️ Корбар зиёдтар пардохт кард, вале танҳо {wx._somoni(dirams)} хост.\n"
               f"Боқимонда {wx._somoni(leftover)} — бо корбар ҳал кунед." if leftover else "")
        )
        keyboard = {"inline_keyboard": [[
            {"text": "✅ Тасдиқ", "callback_data": f"{CB_PAY_OK}:{request.id}"},
            {"text": "❌ Рад", "callback_data": f"{CB_PAY_NO}:{request.id}"},
        ]]}
        await self._send_admin_receipt(raw, mime, caption, keyboard)

        linked = await service.account_for_chat(chat_id) is not None
        await self._progress(
            chat_id,
            f"✅ Чек қабул шуд — {request.public_code}\n"
            f"💰 {wx._somoni(dirams)}\n{read}\n\n"
            "Чек ба админ фиристода шуд. Пул аз 1 то 30 дақиқа ба ҳисоби шумо ворид мешавад "
            "ва ба шумо хабар меояд."
            + (f"\n\n💬 Боқимондаи пули шумо ({wx._somoni(leftover)}) гум намешавад — "
               f"барои гирифтани он бо админ тамос гиред (тугмаи «{wx.T_ADMIN}»)." if leftover else ""),
            progress,
        )
        await self.client.send_message(chat_id, "Менюи асосӣ 👇", reply_markup=wx.teacher_keyboard(linked))

    async def _send_admin_receipt(self, raw: bytes, mime: str, caption: str, keyboard: dict | None) -> None:
        admin = self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID
        is_pdf = mime == "application/pdf"
        payload = {"chat_id": admin, "caption": caption[:1024]}
        if keyboard:
            payload["reply_markup"] = keyboard
        try:
            await self.client.call(
                "sendDocument" if is_pdf else "sendPhoto", payload,
                files={"document" if is_pdf else "photo": (
                    "receipt.pdf" if is_pdf else "receipt.jpg", raw, mime
                )},
            )
        except Exception as e:
            logger.error(f"[sms_watcher] receipt photo to admin failed: {e}")
            try:  # the buttons matter more than the picture
                await self.client.send_message(admin, caption + "\n(расми чек фиристода нашуд)",
                                               reply_markup=keyboard)
            except Exception as e2:
                logger.error(f"[sms_watcher] admin notice failed too: {e2}")

    async def _do_approve_self_topup(self, callback_id: str | None, request_id: str, chat_id: int) -> None:
        result = await service.approve_payment(request_id, self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID)
        await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
        if result.outcome != "applied":
            await self._explain_refusal(chat_id, request_id, result)
            return
        code = result.request.public_code if result.request else "—"
        await self.client.send_message(
            chat_id,
            f"✅ {code} тасдиқ шуд: {fmt_somoni(result.credited_dirams, LANG)} {currency(LANG)} гузаронида шуд.",
        )
        if result.request and result.request.chat_id:
            try:
                await self.client.send_message(
                    result.request.chat_id,
                    f"✅ Дархости пур кардани шумо тасдиқ шуд! "
                    f"{fmt_somoni(result.credited_dirams, LANG)} {currency(LANG)} ба балансатон гузашт.",
                )
            except Exception as e:
                logger.warning(f"[sms_watcher] could not notify depositor after approval: {e}")

    async def _explain_refusal(self, chat_id: int, request_id: str, result) -> None:
        """Say in plain words why an approval did not go through, and what
        the admin can do about it."""
        code = result.request.public_code if result.request else "—"
        if result.outcome == "already_decided":
            status = wx.STATUS_LABEL.get(result.previous_status or "", result.previous_status or "—")
            await self.client.send_message(chat_id, f"ℹ️ {code} аллакай ҳал шудааст: {status}.")
            return
        if result.outcome == "not_found":
            await self.client.send_message(chat_id, "ℹ️ Ин дархост ёфт нашуд.")
            return
        if result.outcome == "duplicate_receipt":
            await self.client.send_message(
                chat_id, f"⛔ {code}: ҳамин чек (ҳамон файл ва маблағ) аллакай ба ин корбар гузаронида шуда буд. "
                         "Баланс тағйир наёфт. Агар пардохти дигар бошад, «❌ Рад» кунед ва чеки навро пурсед.",
            )
            return
        if result.outcome == "duplicate_reference":
            ref, other = await wx.reference_clash(request_id)
            await self.client.send_message(
                chat_id,
                f"⚠️ {code}: рақами амалиёти чек ({ref or '—'}) аллакай дар дархости тасдиқшудаи "
                f"{other or '—'} ҳаст. Эҳтимол ҳамон пардохт дубора фиристода шудааст.\n\n"
                "Агар мутмаин ҳастед, ки ин пардохти нав аст:",
                reply_markup={"inline_keyboard": [[
                    {"text": "✅ Ба ҳар ҳол тасдиқ", "callback_data": f"{CB_PAY_FORCE}:{request_id}"},
                    {"text": "❌ Рад", "callback_data": f"{CB_PAY_NO}:{request_id}"},
                ]]},
            )
            return
        await self.client.send_message(chat_id, f"Тасдиқ нашуд ({code}): {result.outcome}")

    async def _do_reject_self_topup(self, callback_id: str | None, request_id: str, chat_id: int) -> None:
        result = await service.reject_payment(
            request_id, self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID, note="Аз SMS-watcher бот рад шуд",
        )
        await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
        if result.outcome != "applied":
            await self.client.send_message(chat_id, f"Амал иҷро нашуд: {result.outcome}")
            return
        await self.client.send_message(chat_id, "❌ Рад карда шуд.")
        if result.request and result.request.chat_id:
            try:
                await self.client.send_message(
                    result.request.chat_id,
                    "❌ Дархости пур кардани шумо рад карда шуд. Бо админ алоқа гиред: @mahkamjon9898",
                )
            except Exception as e:
                logger.warning(f"[sms_watcher] could not notify depositor after rejection: {e}")

    # -- teacher menu ------------------------------------------------------

    async def _teacher_menu(self, chat_id: int, text_body: str | None = None) -> None:
        account = await service.account_for_chat(chat_id)
        await self.client.send_message(
            chat_id,
            text_body or wx.welcome_text(account.full_name if account else None),
            reply_markup=(KEYBOARD if chat_id == self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID
                          else wx.teacher_keyboard(account is not None)),
        )

    async def _show_balance(self, chat_id: int) -> None:
        account = await service.account_for_chat(chat_id)
        if account is None:
            await self._start_link(chat_id, intro=wx.LINK_PROMPT)
            return
        balance = await service.current_balance_dirams(account.user_id)
        open_req = await service.open_request_for_user(account.user_id)
        lines = [
            f"💳 {account.full_name} (#{account.short_id or '—'})",
            f"Баланс: {fmt_somoni(balance, LANG)} {currency(LANG)}",
        ]
        if open_req is not None:
            lines.append(
                f"\n{wx.STATUS_LABEL.get(open_req.status, open_req.status)}: {open_req.public_code} · "
                f"{fmt_somoni(open_req.requested_dirams, LANG)} {currency(LANG)}"
            )
        await self.client.send_message(chat_id, "\n".join(lines), reply_markup=wx.teacher_keyboard(True))

    async def _show_history(self, chat_id: int) -> None:
        account = await service.account_for_chat(chat_id)
        if account is None:
            await self._start_link(chat_id, intro=wx.LINK_PROMPT)
            return
        requests = await service.list_requests(account.user_id, limit=8)
        await self.client.send_message(chat_id, wx.history_text(requests), reply_markup=wx.teacher_keyboard(True))

    async def _contact_admin(self, chat_id: int) -> None:
        await self.client.send_message(
            chat_id,
            "Агар савол ё мушкилӣ бошад, ба админ нависед:",
            reply_markup={"inline_keyboard": [
                [{"text": "💬 Навиштан ба админ", "url": wx.ADMIN_CONTACT_URL}],
                [{"text": "🌐 Сомонаи Rahnamo", "url": wx.SITE_URL}],
            ]},
        )

    async def _start_link(self, chat_id: int, then_topup: int | None | bool = False,
                          intro: str = "", then_create: bool = False,
                          then_library: bool = False) -> None:
        """Log the chat in to a Rahnamo account (phone + password).
        ``then_topup`` (False, or a tariff in somoni / None for "any
        amount") continues straight into the top-up once logged in."""
        if await service.account_for_chat(chat_id) is not None:
            await self._teacher_menu(chat_id, "Шумо аллакай ба ҳисоб ворид шудаед ✅")
            return
        self._link[chat_id] = {"stage": "phone", "then_topup": then_topup, "then_create": then_create,
                               "then_library": then_library}
        await self.client.send_message(
            chat_id,
            intro + "Рақами телефонеро, ки бо он дар Rahnamo сабти ном кардаед, нависед (масалан: 928415552).\n\n"
            "Бекор кардан: /cancel",
            reply_markup={"remove_keyboard": True},
        )

    async def _handle_link_step(self, chat_id: int, message: dict) -> None:
        state = self._link.get(chat_id)
        if state is None:
            return
        body = (message.get("text") or "").strip()
        if body.lower() in ("/cancel", "бекор", "cancel"):
            self._link.pop(chat_id, None)
            await self._teacher_menu(chat_id, "Бекор карда шуд.")
            return
        if not body:
            return

        if state["stage"] == "phone":
            state["phone"] = body
            state["stage"] = "password"
            await self.client.send_message(
                chat_id,
                "Акнун пароли Rahnamo-ро нависед.\n"
                "🔒 Паём бо парол фавран аз чат нест карда мешавад ва дар ҳеҷ ҷо нигоҳ дошта намешавад.",
            )
            return

        # Password: use it once, then wipe the message that carried it.
        self._link.pop(chat_id, None)
        sender = message.get("from") or {}
        result = None
        try:
            result = await service.link_by_password(
                state["phone"], body, chat_id, sender.get("id"), sender.get("username"),
            )
        except Exception as e:
            logger.error(f"[sms_watcher] password link failed: {type(e).__name__}: {e}")
        finally:
            message_id = message.get("message_id")
            if message_id:
                try:
                    await self.client.delete_message(chat_id, message_id)
                except Exception as e:
                    logger.warning(f"[sms_watcher] could not delete password message: {e}")

        replies = {
            "bad_credentials": "Рақам ё парол нодуруст аст. Аз нав кӯшиш кунед.",
            "bad_phone": "Рақами телефон нодуруст аст. Масалан: 928415552",
            "chat_taken": "Ин Telegram аллакай ба ҳисоби дигари Rahnamo пайваст аст.",
            "throttled": "Кӯшишҳо зиёд шуданд. Баъд аз чанд дақиқа аз нав кӯшиш кунед.",
        }
        if result is None:
            await self._teacher_menu(
                chat_id, "⚠️ Хатогии техникӣ. Лутфан баъдтар аз нав кӯшиш кунед ё ба админ нависед.",
            )
            return
        if result.outcome == "linked" and result.account is not None:
            await self._teacher_menu(
                chat_id,
                f"✅ Шумо ворид шудед: {result.account.full_name} (#{result.account.short_id or '—'}).\n"
                "Ин Telegram ба ҳисоби шумо пайваст монд — дигар парол лозим нест.",
            )
            then = state.get("then_topup", False)
            if then is not False:
                await self._start_self_topup(chat_id, preset_somoni=then)
            elif state.get("then_create"):
                await self.maker.start(chat_id)
            elif state.get("then_library"):
                await self.library.open(chat_id)
            return
        await self._teacher_menu(chat_id, replies.get(result.outcome, "Пайваст кардан нашуд."))

    async def _redeem_link(self, chat_id: int, payload: str, sender: dict) -> bool:
        """A website "connect Telegram" token or 6-digit code given via /start."""
        is_code = payload.isdigit() and len(payload) == 6
        if not is_code and len(payload) < 20:
            return False
        result = await service.redeem_link_token(payload, chat_id, sender.get("id"), sender.get("username"))
        if result.outcome in ("linked", "already_linked") and result.account is not None:
            await self._teacher_menu(chat_id, f"✅ Ҳисоб пайваст шуд: {result.account.full_name}.")
        else:
            await self._teacher_menu(chat_id, "Ин рамзи пайвасткунӣ кор намекунад ё мӯҳлаташ гузаштааст.")
        return True

    async def _confirm_logout(self, chat_id: int) -> None:
        account = await service.account_for_chat(chat_id)
        if account is None:
            await self._teacher_menu(chat_id, "Шумо ба ягон ҳисоби Rahnamo пайваст нестед.")
            return
        await self.client.send_message(
            chat_id,
            f"Аз ҳисоби {account.full_name} (#{account.short_id or '—'}) бароед?\n"
            "Пас аз баромадан баланс ва пардохтҳо дар бот дида намешаванд.",
            reply_markup={"inline_keyboard": [[
                {"text": "✅ Ҳа, баромадан", "callback_data": "logout:yes"},
                {"text": "❌ Не", "callback_data": "logout:no"},
            ]]},
        )

    async def _handle_teacher_message(self, chat_id: int, message: dict) -> None:
        body = (message.get("text") or "").strip()
        sender = message.get("from") or {}

        if body.startswith("/start"):
            payload = wx.parse_start_payload(body)
            somoni = wx.tariff_from_payload(payload)
            if somoni is not None:
                await self._start_self_topup(chat_id, preset_somoni=somoni)
                return
            if payload and await self._redeem_link(chat_id, payload, sender):
                return
            await self._teacher_menu(chat_id)
            return

        if body in (wx.T_TOPUP, wx.T_TARIFFS, "/pay", "/topup", "/tariffs"):
            # The tariffs/promo button is gone; keyboards sent before still
            # show it, so it leads to the top-up instead.
            await self._start_self_topup(chat_id)
        elif body in (wx.T_BALANCE, "/balance"):
            await self._show_balance(chat_id)
        elif body in (wx.T_HISTORY, "/history"):
            await self._show_history(chat_id)
        elif body in (wx.T_LINK, wx.T_LINK_OLD, "/link", "/login"):
            await self._start_link(chat_id)
        elif body in (wx.T_ADMIN, "/admin", "/help"):
            await self._contact_admin(chat_id)
        elif body in (wx.T_LOGOUT, "/logout"):
            await self._confirm_logout(chat_id)
        elif message.get("photo") or message.get("document"):
            await self._teacher_menu(
                chat_id, f"Барои фиристодани чек аввал тугмаи «{wx.T_TOPUP}»-ро пахш кунед.",
            )
        else:
            await self._teacher_menu(chat_id, "Лутфан яке аз тугмаҳои поёнро интихоб кунед.")

    # -- admin tools -------------------------------------------------------

    async def _show_pending(self, chat_id: int) -> None:
        reviews = await service.list_pending_reviews(limit=10)
        if not reviews:
            await self.client.send_message(chat_id, "Ҳеҷ дархост дар интизор нест ✅", reply_markup=KEYBOARD)
            return
        total = await service.count_pending_reviews()
        await self.client.send_message(
            chat_id, f"📥 Дар интизор: {total}", reply_markup=KEYBOARD,
        )
        for r in reviews:
            caption = (
                f"🧾 {r.public_code}\n"
                f"👤 {r.full_name} (#{r.short_id or '—'})\n"
                f"💰 {wx._somoni(r.requested_dirams)}\n"
                f"🕒 {wx.ago(r.created_at)} пеш"
            )
            keyboard = {"inline_keyboard": [[
                {"text": "✅ Тасдиқ", "callback_data": f"{CB_PAY_OK}:{r.id}"},
                {"text": "❌ Рад", "callback_data": f"{CB_PAY_NO}:{r.id}"},
            ]]}
            await self._send_receipt(chat_id, r.receipt_path, r.receipt_mime, caption, keyboard)

    async def _send_receipt(self, chat_id: int, receipt_path: str | None, mime: str | None,
                            caption: str, keyboard: dict) -> None:
        local = None
        if receipt_path and receipt_path.startswith("/uploads/receipts/"):
            local = os.path.join(_RECEIPTS_DIR, os.path.basename(receipt_path))
        if local and os.path.isfile(local):
            is_pdf = (mime == "application/pdf") or local.endswith(".pdf")
            try:
                with open(local, "rb") as fh:
                    raw = fh.read()
                await self.client.call(
                    "sendDocument" if is_pdf else "sendPhoto",
                    {"chat_id": chat_id, "caption": caption, "reply_markup": keyboard},
                    files={"document" if is_pdf else "photo": (
                        os.path.basename(local), raw, "application/pdf" if is_pdf else "image/png"
                    )},
                )
                return
            except Exception as e:
                logger.warning(f"[sms_watcher] could not send receipt file: {e}")
        link = f"\nЧек: {_SITE_BASE_URL}{receipt_path}" if receipt_path else "\nЧек: —"
        await self.client.send_message(chat_id, caption + link, reply_markup=keyboard)

    async def _admin_search(self, chat_id: int, query: str) -> None:
        found = await topup.find_user(query)
        if found is None:
            candidates = await topup.search_users(query)
            if len(candidates) == 1:
                found = candidates[0]
            elif candidates:
                lines = "\n".join(
                    f"#{c.short_id or '—'} · {c.full_name} ({fmt_somoni(c.balance_dirams, LANG)} {currency(LANG)})"
                    for c in candidates
                )
                await self.client.send_message(
                    chat_id, f"Якчанд корбар ёфт шуд, ID-ро нависед:\n{lines}", reply_markup=KEYBOARD,
                )
                self._admin_mode[chat_id] = {"mode": "search"}
                return
        if found is None:
            await self.client.send_message(chat_id, f"«{query}» ёфт нашуд.", reply_markup=KEYBOARD)
            return

        requests = await service.list_requests(found.user_id, limit=5)
        await self.client.send_message(
            chat_id,
            f"👤 {found.full_name} (#{found.short_id or '—'})\n"
            f"Баланс: {fmt_somoni(found.balance_dirams, LANG)} {currency(LANG)}\n"
            f"Telegram: {'пайваст ✅' if found.chat_id else 'пайваст нест'}\n\n"
            + wx.history_text(requests),
            reply_markup={"inline_keyboard": [[
                {"text": "💰 Пур кардан", "callback_data": f"{CB_USER_TOPUP}:{found.user_id}"},
            ]]},
        )

    async def _prepare_broadcast(self, chat_id: int, body: str) -> None:
        people = await wx.audience(exclude=chat_id)
        key = topup.new_idempotency_key()
        self._broadcasts[key] = body
        await self.client.send_message(
            chat_id,
            f"Пешнамоиш:\n\n{body}\n\n— — —\nҚабулкунандагон: {len(people)} нафар. Фиристам?",
            reply_markup={"inline_keyboard": [[
                {"text": "✅ Фиристодан", "callback_data": f"{CB_BROADCAST_OK}:{key}"},
                {"text": "❌ Бекор", "callback_data": f"{CB_BROADCAST_NO}:{key}"},
            ]]},
        )

    async def _run_broadcast(self, admin_chat: int, body: str) -> None:
        people = await wx.audience(exclude=admin_chat)
        sent = failed = 0
        for target in people:
            if self._stopping.is_set():
                break
            try:
                await self.client.send_message(target, body)
                sent += 1
            except TelegramApiError as e:
                failed += 1
                if e.status == 403:  # the user blocked the bot
                    await wx.mark_blocked(target)
            except Exception:
                failed += 1
            await asyncio.sleep(0.05)  # well under Telegram's ~30 msg/s limit
        await self.client.send_message(
            admin_chat, f"📣 Паём фиристода шуд: {sent} нафар. Нарасид: {failed}.", reply_markup=KEYBOARD,
        )

    async def _handle_admin_mode(self, chat_id: int, body: str) -> None:
        state = self._admin_mode.pop(chat_id, None)
        if state is None:
            return
        if body.lower() in ("/cancel", "бекор", "cancel"):
            await self.client.send_message(chat_id, "Бекор карда шуд.", reply_markup=KEYBOARD)
            return
        if state["mode"] == "search":
            await self._admin_search(chat_id, body)
        elif state["mode"] == "broadcast":
            await self._prepare_broadcast(chat_id, body)

    async def _review_feed_loop(self) -> None:
        """Every few seconds, send the admin each new payment request that
        did not come through this bot (the website, the other bot): the
        receipt photo, who sent it, and approve / reject buttons."""
        admin = self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID
        while not self._stopping.is_set():
            try:
                for r in await wx.requests_to_announce():
                    if not await wx.claim_notification(r.id):
                        continue
                    keyboard = {"inline_keyboard": [[
                        {"text": "✅ Тасдиқ", "callback_data": f"{CB_PAY_OK}:{r.id}"},
                        {"text": "❌ Рад", "callback_data": f"{CB_PAY_NO}:{r.id}"},
                    ]]}
                    await self._send_receipt(admin, r.receipt_path, r.receipt_mime,
                                             wx.request_caption(r), keyboard)
            except Exception as e:
                logger.warning(f"[sms_watcher] review feed failed: {type(e).__name__}: {e}")
            await self._sleep(REVIEW_FEED_SECONDS)

    async def _daily_report_loop(self) -> None:
        """Every evening (21:00 Dushanbe) send the trusted admin the day's
        numbers. The sent date is stored, so a restart neither repeats nor
        skips the report."""
        while not self._stopping.is_set():
            try:
                last = await service.get_state(wx.DAILY_REPORT_STATE_KEY)
                due = wx.daily_report_due(last)
                if due.due:
                    report = await wx.admin_report(1, "Ҳисоботи рӯзона")
                    await self.client.send_message(
                        self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID, report, reply_markup=KEYBOARD,
                    )
                    await service.set_state(wx.DAILY_REPORT_STATE_KEY, due.date_key)
            except Exception as e:
                logger.warning(f"[sms_watcher] daily report failed: {e}")
            await self._sleep(300)

    async def handle_callback(self, callback: dict) -> None:
        sender = callback.get("from") or {}
        sender_id = sender.get("id")
        message = callback.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        data = callback.get("data") or ""
        callback_id = callback.get("id")
        if chat_id is None:
            return

        if data.startswith(CB_MAKE):
            # A tap here means "make a material now": leave any other step.
            self._selftopup.pop(chat_id, None)
            self._link.pop(chat_id, None)
            await self.maker.handle_callback(chat_id, callback_id, data, message.get("message_id"))
            return

        if data.startswith(CB_LIBRARY):
            await self.library.handle_callback(chat_id, callback_id, data, message.get("message_id"))
            return

        # Self-serve top-up callbacks: open to ANY sender, since these are
        # the ordinary-teacher flow, not the admin one.
        if data.startswith("tariff:"):
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            try:
                somoni = int(data.split(":", 1)[1])
            except ValueError:
                return
            if wx.tariff_by_somoni(somoni):
                await self._start_self_topup(chat_id, preset_somoni=somoni)
            return
        if data in ("logout:yes", "logout:no"):
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            if data == "logout:no":
                await self._teacher_menu(chat_id, "Хуб, шумо дар ҳисоб мондед.")
                return
            self._selftopup.pop(chat_id, None)
            self._link.pop(chat_id, None)
            await wx.unlink_chat(chat_id)
            await self._teacher_menu(
                chat_id,
                "🚪 Шумо аз ҳисоби Rahnamo баромадед.\n"
                "Ҳисоб, баланс ва пардохтҳо дар сомона бетағйир мемонанд. "
                f"Барои аз нав ворид шудан тугмаи «{wx.T_LINK}»-ро пахш кунед.",
            )
            return
        if data == "selftopup:start":
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            await self._start_self_topup(chat_id)
            return
        if data == "selftopup:force":
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            state = self._selftopup.get(chat_id)
            if state is None or state.get("stage") != "unread":
                return
            await self._submit_receipt(chat_id, state["declared_dirams"])
            return
        if data in ("selftopup:mismatch_yes", "selftopup:mismatch_no", "selftopup:mismatch_mine"):
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            state = self._selftopup.get(chat_id)
            if state is None or state.get("stage") not in ("mismatch", "unread"):
                return
            if data == "selftopup:mismatch_no":
                self._selftopup.pop(chat_id, None)
                await self.client.send_message(
                    chat_id,
                    "Бекор карда шуд. Барои аз нав кӯшиш кардан, чекро дубора фиристед.\n"
                    f"Агар пулро аллакай фиристода бошед — тугмаи «{wx.T_ADMIN}»-ро пахш кунед.",
                )
                return
            if data == "selftopup:mismatch_mine":
                if state.get("stage") != "mismatch" or state["ocr_amount"] <= state["declared_dirams"]:
                    return
                await self._submit_receipt(
                    chat_id, state["declared_dirams"],
                    leftover=state["ocr_amount"] - state["declared_dirams"],
                )
                return
            await self._submit_receipt(chat_id, state["ocr_amount"])
            return

        # Everything else (manual credit, approve/reject a self-topup
        # request) is an admin decision — the trusted id only.
        if sender_id != self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID:
            return
        # rsplit, not split: these prefixes contain a colon themselves
        # ("swcredit:ok"), so splitting from the left would leave "ok:"
        # glued onto the id/key instead of cutting it off.
        if data.startswith(CB_CREDIT_OK + ":"):
            await self._do_credit(callback_id, data.rsplit(":", 1)[-1], chat_id)
        elif data.startswith(CB_CREDIT_NO + ":"):
            self._staged.pop(data.rsplit(":", 1)[-1], None)
            self._reset_topup(chat_id)
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            await self.client.send_message(chat_id, "Бекор карда шуд.", reply_markup=KEYBOARD)
        elif data.startswith(CB_PAY_OK + ":"):
            await self._do_approve_self_topup(callback_id, data.rsplit(":", 1)[-1], chat_id)
        elif data.startswith(CB_PAY_NO + ":"):
            await self._do_reject_self_topup(callback_id, data.rsplit(":", 1)[-1], chat_id)
        elif data.startswith(CB_PAY_FORCE + ":"):
            # The admin looked at the clash and says this is a new payment:
            # drop this request's reference so the unique index no longer
            # ties it to the other one, then approve as usual. The file and
            # amount duplicate check inside approve_payment still applies.
            request_id = data.rsplit(":", 1)[-1]
            await wx.forget_reference(request_id, sender_id)
            await self._do_approve_self_topup(callback_id, request_id, chat_id)
        elif data.startswith(CB_BROADCAST_OK + ":") or data.startswith(CB_BROADCAST_NO + ":"):
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            body = self._broadcasts.pop(data.rsplit(":", 1)[-1], None)
            if body is None:
                await self.client.send_message(chat_id, "Ин паём аллакай фиристода ё бекор шудааст.", reply_markup=KEYBOARD)
            elif data.startswith(CB_BROADCAST_NO + ":"):
                await self.client.send_message(chat_id, "Бекор карда шуд.", reply_markup=KEYBOARD)
            else:
                await self.client.send_message(chat_id, "📣 Фиристодан сар шуд...", reply_markup=KEYBOARD)
                asyncio.create_task(self._run_broadcast(chat_id, body))
        elif data.startswith(CB_USER_TOPUP + ":"):
            await self.client.call("answerCallbackQuery", {"callback_query_id": callback_id})
            found = await topup.find_user(data.rsplit(":", 1)[-1])
            if found is None:
                await self.client.send_message(chat_id, "Корбар ёфт нашуд.", reply_markup=KEYBOARD)
                return
            self._topup[chat_id] = {"stage": "amount", "user": found}
            await self.client.send_message(
                chat_id, f"{found.full_name}: чанд сомонӣ гузаронам? (рақам нависед)", reply_markup=KEYBOARD,
            )

    async def handle_update(self, update: dict) -> None:
        if "callback_query" in update:
            await self.handle_callback(update["callback_query"])
            return

        message = update.get("message") or {}
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        sender = message.get("from") or {}
        sender_id = sender.get("id")
        text_body = message.get("text") or ""

        if chat_id is None or sender_id is None:
            return

        # Self-serve top-up is open to anyone already in that conversation —
        # checked before the trusted-id gate, since every such sender is by
        # definition not the trusted admin. Takes photo/document messages
        # too (the receipt step), not just text.
        if chat.get("type", "private") != "private":
            return
        await wx.remember_chat(chat_id, sender.get("username"), sender.get("first_name"))

        # A menu button or a command always means "do this now". Without
        # this, a teacher in the middle of a top-up who pressed "Тарифҳо"
        # got "Ин рақам нест" for every button, stuck in the amount step;
        # an admin in broadcast mode would have broadcast the button text.
        stripped_text = text_body.strip()
        if stripped_text in MENU_LABELS or (
            stripped_text.startswith("/") and stripped_text.lower() != "/cancel"
        ):
            self._selftopup.pop(chat_id, None)
            self._link.pop(chat_id, None)
            self._admin_mode.pop(chat_id, None)
            self._topup.pop(chat_id, None)
            self.maker.forget(chat_id)

        # Open to everyone, the admin included.
        if stripped_text in (wx.T_CREATE, "/create"):
            await self.maker.start(chat_id)
            return
        if stripped_text in (wx.T_MATERIALS, "/materials"):
            await self.library.open(chat_id)
            return

        if chat_id in self._selftopup:
            await self.handle_self_topup_message(chat_id, message)
            return
        if chat_id in self._link:
            await self._handle_link_step(chat_id, message)
            return
        # The admin's bank SMS stays a bank SMS, also while the bot is
        # waiting for the topic of a lesson: a payment must not be missed.
        is_bank_sms = (sender_id == self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID
                       and extract_amount(text_body)[1] is not None)  # has a currency
        if self.maker.wants_text(chat_id) and not is_bank_sms:
            await self.maker.handle_topic(chat_id, message)
            return

        if sender_id != self.settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID:
            await self._handle_teacher_message(chat_id, message)
            return
        if not text_body.strip():
            return

        stripped = text_body.strip()

        if chat_id in self._admin_mode:
            await self._handle_admin_mode(chat_id, stripped)
            return

        if stripped == LABEL_PENDING or stripped == "/pending":
            await self._show_pending(chat_id)
            return
        if stripped == LABEL_SEARCH or stripped == "/find":
            self._admin_mode[chat_id] = {"mode": "search"}
            await self.client.send_message(
                chat_id, "ID (#123456), рақами телефон ё номро нависед. Бекор: /cancel", reply_markup=KEYBOARD,
            )
            return
        if stripped == LABEL_BROADCAST or stripped == "/broadcast":
            self._admin_mode[chat_id] = {"mode": "broadcast"}
            count = len(await wx.audience(exclude=chat_id))
            await self.client.send_message(
                chat_id,
                f"Матни паёмро нависед — он ба ҳамаи {count} корбари бот фиристода мешавад.\n"
                "Пеш аз фиристодан пешнамоиш нишон дода мешавад. Бекор: /cancel",
                reply_markup=KEYBOARD,
            )
            return

        if chat_id in self._topup:
            await self._handle_topup_step(chat_id, text_body)
            return

        if stripped in (LABEL_WEEK, "/stats_week"):
            reply = await wx.admin_report(7, "Ҳисоботи ҳафтагӣ")
        elif stripped in (LABEL_MONTH, "/stats_month"):
            reply = await wx.admin_report(30, "Ҳисоботи моҳона")
        elif stripped in (LABEL_TOPUP, "/topup"):
            self._topup[chat_id] = {"stage": "user"}
            await self.client.send_message(
                chat_id,
                "Кадом корбарро пур кунам? ID (#123456), рақами телефон ё ному насаб нависед.",
                reply_markup=KEYBOARD,
            )
            return
        elif stripped == "/start":
            reply = (
                "Салом! Матни SMS-и бонкро (ки пул омадани гуфта мешавад) инҷо фиристед — "
                "худкор тафтиш мекунам. Ё яке аз тугмаҳоро пахш кунед."
            )
        elif stripped.startswith("/"):
            reply = "Фармонҳо: тугмаҳои поён, ё дархости веб-сомона. Матни дигар ҳама SMS-и бонк ҳисобида мешавад."
        else:
            reply = await process_forwarded_sms(text_body)

        await self.client.send_message(chat_id, reply, reply_markup=KEYBOARD)

    async def _poll(self) -> None:
        offset = await service.get_poll_offset(BOT_NAME)
        logger.info(f"[{BOT_NAME}] resuming long-poll from offset {offset}")

        while not self._stopping.is_set():
            try:
                updates = await self.client.get_updates(
                    offset, self.settings.TELEGRAM_POLL_TIMEOUT_SECONDS
                )
            except TelegramApiError as e:
                delay = e.retry_after or self.settings.TELEGRAM_POLL_ERROR_BACKOFF_SECONDS
                logger.warning(f"[{BOT_NAME}] getUpdates rejected ({e}); backing off {delay:.1f}s")
                await self._sleep(delay)
                continue
            except TelegramTransportError as e:
                logger.warning(f"[{BOT_NAME}] getUpdates unreachable ({e}); backing off")
                await self._sleep(self.settings.TELEGRAM_POLL_ERROR_BACKOFF_SECONDS)
                continue

            for update in updates:
                update_id = update.get("update_id")
                if update_id is None:
                    continue
                offset = max(offset, update_id + 1)
                try:
                    if not await service.claim_update(BOT_NAME, update_id):
                        continue
                    await self.handle_update(update)
                except Exception as e:
                    logger.error(f"[{BOT_NAME}] update {update_id} failed: {type(e).__name__}: {e}")

            if updates:
                try:
                    await service.set_poll_offset(BOT_NAME, offset)
                except Exception as e:
                    logger.warning(f"[{BOT_NAME}] could not persist poll offset {offset}: {e}")

    async def run(self) -> None:
        try:
            me = await self.client.call("getMe")
            logger.info(f"SMS watcher bot online: @{me.get('username')}")
            await wx.ensure_audience_table()
            await self.client.set_my_commands(wx.TEACHER_COMMANDS)
            await self.maker.report_interrupted()
            report_task = asyncio.create_task(self._daily_report_loop())
            feed_task = asyncio.create_task(self._review_feed_loop())
            try:
                await self._poll()
            finally:
                report_task.cancel()
                feed_task.cancel()
                await self.library.aclose()
                await self.maker.aclose()
        finally:
            await self.client.aclose()


async def main() -> int:
    settings = get_telegram_settings()
    if not settings.TELEGRAM_SMS_WATCHER_BOT_TOKEN.strip():
        logger.error("TELEGRAM_SMS_WATCHER_BOT_TOKEN is not set in backend/.env")
        return 2
    if not settings.TELEGRAM_SMS_WATCHER_TRUSTED_ID:
        logger.error("TELEGRAM_SMS_WATCHER_TRUSTED_ID is not set in backend/.env")
        return 2

    bot = SmsWatcherBot()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, bot.request_stop)
        except NotImplementedError:
            pass

    try:
        await bot.run()
    except KeyboardInterrupt:
        bot.request_stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
