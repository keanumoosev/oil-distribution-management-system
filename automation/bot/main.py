"""Engine Oil Logistics - Telegram anbar botu.

* Hər gün DAILY_REPORT_TIME-da günlük hesabat göndərir.
* Hər ALERT_INTERVAL_MINUTES dəqiqədən bir az qalan məhsulları yoxlayır
  və yalnız YENİ az qalanlar üçün xəbərdarlıq göndərir.
* /start və düymələrlə (inline keyboard) istənilən vaxt məlumat almaq olar.
"""
import logging
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)

from . import db, orders, reports, state
from .api import Backend
from .config import Settings

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
log = logging.getLogger("oil-bot")

S = Settings()
ENGINE = db.make_engine(S.database_url)
BACKEND = Backend(S.backend_url, S.api_email, S.api_password)

def build_menu(order_actions_enabled: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("📦 Anbar qalığı", callback_data="stock"),
         InlineKeyboardButton("⚠️ Az qalanlar", callback_data="low")],
        [InlineKeyboardButton("🧾 Bugünkü sifarişlər", callback_data="orders"),
         InlineKeyboardButton("🚚 Çatdırılmalar", callback_data="deliveries")],
        [InlineKeyboardButton("📊 Tam hesabat", callback_data="daily")],
    ]
    if order_actions_enabled:  # write actions need the bot's backend service account
        rows.insert(0, [InlineKeyboardButton("➕ Yeni sifariş", callback_data="nw"),
                        InlineKeyboardButton("📋 Açıq sifarişlər", callback_data="ol")])
    return InlineKeyboardMarkup(rows)


MENU = build_menu(BACKEND.enabled)
BACK = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Menyu", callback_data="menu"),
                              InlineKeyboardButton("🔄 Yenilə", callback_data="__refresh__")]])


def is_allowed(chat_id: int, allowed_ids: set[int]) -> bool:
    """Only listed chats may use the bot. An empty list means nobody (never "everybody")."""
    return chat_id in allowed_ids


def allowed(chat_id: int) -> bool:
    return is_allowed(chat_id, S.allowed_chat_ids)


def build(kind: str) -> str:
    if kind == "stock":
        return reports.fmt_stock(db.stock_by_location(ENGINE))
    if kind == "low":
        return reports.fmt_low_stock(db.low_stock(ENGINE, S.low_stock_threshold), S.low_stock_threshold)
    if kind == "orders":
        return reports.fmt_orders_today(db.orders_today(ENGINE, S.timezone))
    if kind == "deliveries":
        return reports.fmt_deliveries(db.active_deliveries(ENGINE))
    if kind == "daily":
        return reports.fmt_daily(
            db.stock_by_location(ENGINE), db.low_stock(ENGINE, S.low_stock_threshold),
            db.orders_today(ENGINE, S.timezone), db.active_deliveries(ENGINE),
            S.low_stock_threshold, datetime.now(S.timezone))
    raise ValueError(kind)


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update.effective_chat.id):
        # Silent for strangers. The owner reads the ID from `docker compose logs` and adds it to TELEGRAM_CHAT_IDS.
        log.warning("Unauthorized /start from chat_id=%s (ignored)", update.effective_chat.id)
        return
    await update.message.reply_text("🛢 <b>Engine Oil Logistics</b>\nNə görmək istəyirsiniz?",
                                    reply_markup=MENU, parse_mode=ParseMode.HTML)


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not allowed(q.message.chat_id):
        return
    kind = q.data
    if kind == "menu":
        await q.edit_message_text("🛢 <b>Engine Oil Logistics</b>\nNə görmək istəyirsiniz?",
                                  reply_markup=MENU, parse_mode=ParseMode.HTML)
        return
    if kind == "__refresh__":
        kind = ctx.user_data.get("last", "daily")
    ctx.user_data["last"] = kind
    try:
        text = build(kind)
    except Exception:
        log.exception("DB xətası")
        text = "❌ Verilənlər bazasına qoşulmaq mümkün olmadı."
    # Eyni mətn olduqda Telegram xəta verməsin deyə vaxt damğası əlavə olunur
    text += f"\n\n<i>Yeniləndi: {datetime.now(S.timezone):%H:%M:%S}</i>"
    await q.edit_message_text(text[:4000], reply_markup=BACK, parse_mode=ParseMode.HTML)


async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE):
    """Last line of defence: log the error and keep the bot running."""
    log.error("Unhandled error", exc_info=ctx.error)


async def daily_job(ctx: ContextTypes.DEFAULT_TYPE):
    try:
        text = build("daily")
    except Exception:
        log.exception("Daily report failed (will try again tomorrow)")
        return
    for chat_id in S.allowed_chat_ids:
        await ctx.bot.send_message(chat_id, text[:4000], parse_mode=ParseMode.HTML, reply_markup=MENU)
    log.info("Günlük hesabat göndərildi")


async def alert_job(ctx: ContextTypes.DEFAULT_TYPE):
    try:
        rows = db.low_stock(ENGINE, S.low_stock_threshold)
    except Exception:
        log.exception("Low-stock check failed (will retry at the next interval)")
        return
    fresh, keys = state.new_alerts(rows, state.load(S.state_file))
    state.save(S.state_file, keys)
    if not fresh:
        return
    text = "🚨 <b>Yeni xəbərdarlıq</b>\n\n" + reports.fmt_low_stock(fresh, S.low_stock_threshold)
    for chat_id in S.allowed_chat_ids:
        await ctx.bot.send_message(chat_id, text[:4000], parse_mode=ParseMode.HTML)
    log.info("%d yeni az-qalıq xəbərdarlığı göndərildi", len(fresh))


def main():
    app = Application.builder().token(S.bot_token).build()
    app.bot_data.update(backend=BACKEND, allowed_ids=S.allowed_chat_ids, menu=MENU)
    app.add_handler(CommandHandler(["start", "menu"], start))
    # Interactive order handling (create / list / confirm / dispatch / load checked / cancel)
    for pattern, handler in [
        (r"^nw$", orders.new_order), (r"^ncp:\d+$", orders.customer_page), (r"^nc:\d+$", orders.pick_customer),
        (r"^nl:\d+$", orders.pick_location), (r"^nsp:\d+$", orders.product_page), (r"^ns:\d+$", orders.pick_product),
        (r"^nq:\d+$", orders.quick_qty), (r"^na$", orders.add_another), (r"^nr$", orders.review),
        (r"^ny$", orders.create), (r"^nx$", orders.abort),
        (r"^(ol|olp:\d+)$", orders.order_list), (r"^ov:[0-9a-f-]{36}$", orders.order_view),
        (r"^oa:[a-z]{2}:[0-9a-f-]{36}$", orders.order_action),
    ]:
        app.add_handler(CallbackQueryHandler(handler, pattern=pattern))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, orders.typed_qty))
    app.add_handler(CallbackQueryHandler(on_button, pattern=r"^(menu|stock|low|orders|deliveries|daily|__refresh__)$"))
    app.add_error_handler(on_error)
    if not S.allowed_chat_ids:
        log.warning("TELEGRAM_CHAT_IDS is empty: the bot will answer nobody and send nothing.")
    app.job_queue.run_daily(daily_job, time=S.daily_report_time.replace(tzinfo=S.timezone), name="daily")
    app.job_queue.run_repeating(alert_job, interval=S.alert_interval_minutes * 60, first=15, name="alerts")
    log.info("Bot işə düşdü (hesabat %s, yoxlama hər %d dəq.)", S.daily_report_time, S.alert_interval_minutes)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
