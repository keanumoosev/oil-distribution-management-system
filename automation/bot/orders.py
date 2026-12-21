"""Interactive order handling for the bot: create an order step by step, list open orders, confirm / dispatch /
mark "load checked" / cancel. Every change goes through the backend API (see api.py).

Callback data (max 64 bytes) is short on purpose:
  nw            start a new order            ncp:<page>  customer pages     nc:<i>   pick customer
  nl:<i>        pick warehouse               nsp:<page>  product pages      ns:<i>   pick product
  nq:<n>        quick quantity               na          add another        nr       review
  ny            create the order             nx          abort the draft
  ol            open orders list             olp:<page>  list pages         ov:<id>  one order
  oa:<code>:<id> action: cf confirm, dp/dy dispatch (ask/yes), lc load checked, cx/cy cancel (ask/yes), hi history
"""
import logging
from html import escape
from typing import Callable, Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from .api import Backend, BackendError
from .reports import STATUS_AZ

log = logging.getLogger("oil-bot.orders")

PER_PAGE = 6
OPEN_STATUSES = ("draft", "confirmed", "dispatched")
QUICK_QTY = (1, 2, 5, 10, 20)


# ---------------------------------------------------------------- pure helpers (unit-tested) -----------
def page_bounds(total: int, page: int, per_page: int = PER_PAGE) -> tuple[int, int, int]:
    """Return (start, end, page) with the page clamped into range."""
    pages = max(1, -(-total // per_page))
    page = min(max(page, 0), pages - 1)
    return page * per_page, min(total, page * per_page + per_page), page


def paged_keyboard(rows: list[tuple[str, str]], page: int, page_prefix: str,
                   extra: Optional[list[list[InlineKeyboardButton]]] = None) -> InlineKeyboardMarkup:
    """One button per row (label, callback_data), with ⬅️ / ➡️ when there is more than one page."""
    start, end, page = page_bounds(len(rows), page)
    keyboard = [[InlineKeyboardButton(label, callback_data=data)] for label, data in rows[start:end]]
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"{page_prefix}:{page - 1}"))
    if end < len(rows):
        nav.append(InlineKeyboardButton("➡️", callback_data=f"{page_prefix}:{page + 1}"))
    if nav:
        keyboard.append(nav)
    return InlineKeyboardMarkup(keyboard + (extra or []))


def parse_qty(text: str, maximum: int) -> Optional[int]:
    """A whole number from 1 to maximum, or None."""
    text = text.strip()
    if not text.isdigit():
        return None
    n = int(text)
    return n if 1 <= n <= maximum else None


def fmt_order(order: dict) -> str:
    lines = [f"🧾 <b>{escape(order['order_number'])}</b> — {STATUS_AZ.get(order['status'], order['status'])}",
             f"👤 {escape(order['customer']['name'])}"]
    total = 0.0
    for it in order.get("items", []):
        line = it["quantity"] * float(it["unit_price"])
        total += line
        lines.append(f"   • {escape(it['product']['name'])} × {it['quantity']} · {float(it['unit_price']):.2f} ₼ = {line:.2f} ₼")
    lines.append(f"💰 {total:,.2f} ₼".replace(",", " "))
    return "\n".join(lines)


def fmt_draft(draft: dict) -> str:
    lines = ["📝 <b>Sifariş xülasəsi</b>",
             f"👤 Müştəri: <b>{escape(draft['customer']['name'])}</b>",
             f"🏭 Anbar: <b>{escape(draft['location']['name'])}</b>"]
    for it in draft["items"]:
        lines.append(f"   • {escape(it['name'])} × {it['qty']}")
    return "\n".join(lines)


EVENT_AZ = {
    "created": "Yaradıldı", "confirmed": "Təsdiqləndi", "dispatched": "Yükləndi və yola düşdü",
    "delivered": "Çatdırıldı", "cancelled": "Ləğv edildi", "load_checked": "Anbarda yük yoxlandı",
    "courier_changed": "Kuryer dəyişdirildi", "handover_offered": "Təhvil təklif olundu",
    "handover_accepted": "Təhvil qəbul edildi", "handover_declined": "Təhvil rədd edildi",
    "handover_withdrawn": "Təhvil geri götürüldü",
}


def fmt_events(order: dict, events: list[dict]) -> str:
    lines = [f"📜 <b>{escape(order['order_number'])}: tarixçə</b>"]
    for ev in events:
        who = (ev.get("actor") or {}).get("full_name", "sistem")
        when = ev["created_at"][:16].replace("T", " ")
        note = f" — “{escape(ev['note'])}”" if ev.get("note") else ""
        lines.append(f"• {when} · {EVENT_AZ.get(ev['action'], ev['action'])} ({escape(who)}){note}")
    return "\n".join(lines)


def order_actions(order: dict) -> InlineKeyboardMarkup:
    oid, st = order["id"], order["status"]
    rows: list[list[InlineKeyboardButton]] = []
    if st == "draft":
        rows.append([InlineKeyboardButton("✅ Təsdiqlə", callback_data=f"oa:cf:{oid}")])
    if st == "confirmed":
        rows.append([InlineKeyboardButton("🚚 Yükləndi (yola sal)", callback_data=f"oa:dp:{oid}")])
    if st == "dispatched":  # the warehouse note is made after the courier has loaded (backend rule)
        rows.append([InlineKeyboardButton("📋 Yük yoxlandı", callback_data=f"oa:lc:{oid}")])
    if st in ("draft", "confirmed"):
        rows.append([InlineKeyboardButton("🗑 Sifarişi ləğv et", callback_data=f"oa:cx:{oid}")])
    rows.append([InlineKeyboardButton("📜 Tarixçə", callback_data=f"oa:hi:{oid}"),
                 InlineKeyboardButton("⬅️ Siyahı", callback_data="ol")])
    return InlineKeyboardMarkup(rows)


# ---------------------------------------------------------------- plumbing ----------------------------
def _allowed(ctx: ContextTypes.DEFAULT_TYPE, chat_id: int) -> bool:
    return chat_id in ctx.application.bot_data["allowed_ids"]


def _backend(ctx: ContextTypes.DEFAULT_TYPE) -> Backend:
    return ctx.application.bot_data["backend"]


def _menu(ctx: ContextTypes.DEFAULT_TYPE) -> InlineKeyboardMarkup:
    return ctx.application.bot_data["menu"]


async def _show(update: Update, text: str, markup: Optional[InlineKeyboardMarkup] = None) -> None:
    """Edit the message under the pressed button, or send a new message after typed text."""
    text = text[:4000]
    q = update.callback_query
    if q:
        try:
            await q.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        except BadRequest as e:
            if "not modified" not in str(e).lower():
                raise
    else:
        await update.effective_message.reply_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


def guarded(fn: Callable):
    """Silent for strangers; friendly message for backend errors; never crashes the bot."""
    async def wrapper(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        if not chat or not _allowed(ctx, chat.id):
            return
        if update.callback_query:
            await update.callback_query.answer()
        try:
            await fn(update, ctx)
        except BackendError as e:
            log.info("Backend refused: %s", e.message)
            await _show(update, f"❌ {escape(e.message)}", _menu(ctx))
        except Exception:
            log.exception("Order handler failed")
            await _show(update, "❌ Gözlənilməz xəta baş verdi. Bir az sonra yenidən cəhd edin.", _menu(ctx))
    wrapper.__name__ = fn.__name__
    return wrapper


def _draft(ctx: ContextTypes.DEFAULT_TYPE) -> dict:
    draft = ctx.user_data.get("draft")
    if not draft:
        raise BackendError("Sifariş sessiyası bitib. Yenidən başlayın: ➕ Yeni sifariş.")
    return draft


def _abort_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("❌ Ləğv et", callback_data="nx")]


# ---------------------------------------------------------------- new order wizard --------------------
@guarded
async def new_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    customers = await _backend(ctx).customers()
    if not customers:
        raise BackendError("Müştəri yoxdur. Əvvəlcə müştərini veb paneldə əlavə edin.")
    ctx.user_data["draft"] = {"customers": [{"id": c["id"], "name": c["name"]} for c in customers], "items": []}
    ctx.user_data.pop("await_qty", None)
    await _customer_page(update, ctx, 0)


async def _customer_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE, page: int):
    draft = _draft(ctx)
    rows = [(c["name"], f"nc:{i}") for i, c in enumerate(draft["customers"])]
    await _show(update, "👤 <b>Müştərini seçin:</b>", paged_keyboard(rows, page, "ncp", [_abort_row()]))


@guarded
async def customer_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await _customer_page(update, ctx, int(update.callback_query.data.split(":")[1]))


@guarded
async def pick_customer(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    draft["customer"] = draft["customers"][int(update.callback_query.data.split(":")[1])]
    stock = await _backend(ctx).inventory()
    draft["stock"] = [r for r in stock if r["available_quantity"] > 0]
    if not draft["stock"]:
        raise BackendError("Anbarda mövcud məhsul yoxdur.")
    locations: dict[str, dict] = {}
    for r in draft["stock"]:
        locations[r["location"]["id"]] = {"id": r["location"]["id"], "name": r["location"]["name"]}
    draft["locations"] = list(locations.values())
    if len(draft["locations"]) == 1:
        draft["location"] = draft["locations"][0]
        await _product_page(update, ctx, 0)
        return
    rows = [[InlineKeyboardButton(loc["name"], callback_data=f"nl:{i}")] for i, loc in enumerate(draft["locations"])]
    await _show(update, "🏭 <b>Hansı anbardan yüklənir?</b>", InlineKeyboardMarkup(rows + [_abort_row()]))


@guarded
async def pick_location(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    draft["location"] = draft["locations"][int(update.callback_query.data.split(":")[1])]
    await _product_page(update, ctx, 0)


def _products_here(draft: dict) -> list[dict]:
    """Products with stock at the chosen warehouse that are not in the draft yet."""
    chosen = {it["product_id"] for it in draft["items"]}
    return [r for r in draft["stock"] if r["location"]["id"] == draft["location"]["id"] and r["product_id"] not in chosen]


async def _product_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE, page: int):
    draft = _draft(ctx)
    products = _products_here(draft)
    draft["products"] = products
    ctx.user_data.pop("await_qty", None)
    extra = []
    if draft["items"]:
        extra.append([InlineKeyboardButton("✅ Yoxla və yarat", callback_data="nr")])
    extra.append(_abort_row())
    if not products:
        text = "📦 Bu anbarda əlavə ediləcək başqa məhsul qalmayıb."
        await _show(update, text, InlineKeyboardMarkup(extra))
        return
    rows = [(f"{r['product']['name']} ({r['available_quantity']})", f"ns:{i}") for i, r in enumerate(products)]
    added = f"\n<i>Əlavə olunub: {len(draft['items'])}</i>" if draft["items"] else ""
    await _show(update, f"📦 <b>Məhsulu seçin</b> (mövcud miqdar mötərizədə):{added}", paged_keyboard(rows, page, "nsp", extra))


@guarded
async def product_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await _product_page(update, ctx, int(update.callback_query.data.split(":")[1]))


@guarded
async def pick_product(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    row = draft["products"][int(update.callback_query.data.split(":")[1])]
    draft["pending"] = {"product_id": row["product_id"], "name": row["product"]["name"], "max": row["available_quantity"]}
    ctx.user_data["await_qty"] = True
    quick = [InlineKeyboardButton(str(n), callback_data=f"nq:{n}") for n in QUICK_QTY if n <= row["available_quantity"]]
    await _show(update, f"🔢 <b>{escape(row['product']['name'])}</b>\nMiqdarı seçin və ya rəqəm yazın "
                        f"(ən çox {row['available_quantity']}):",
                InlineKeyboardMarkup([quick, _abort_row()] if quick else [_abort_row()]))


def _add_item(ctx: ContextTypes.DEFAULT_TYPE, qty: int) -> dict:
    draft = _draft(ctx)
    pending = draft.pop("pending", None)
    if not pending:
        raise BackendError("Əvvəlcə məhsulu seçin.")
    draft["items"].append({"product_id": pending["product_id"], "name": pending["name"], "qty": qty})
    ctx.user_data.pop("await_qty", None)
    return draft


@guarded
async def quick_qty(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    _add_item(ctx, int(update.callback_query.data.split(":")[1]))
    await _after_item(update, ctx)


@guarded
async def typed_qty(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """A number typed while the bot waits for a quantity. Other text is ignored."""
    if not ctx.user_data.get("await_qty"):
        return
    draft = _draft(ctx)
    qty = parse_qty(update.message.text, draft["pending"]["max"])
    if qty is None:
        await update.message.reply_text(f"⚠️ 1 ilə {draft['pending']['max']} arasında tam ədəd yazın.")
        return
    _add_item(ctx, qty)
    await _after_item(update, ctx)


async def _after_item(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    last = draft["items"][-1]
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Başqa məhsul", callback_data="na")],
        [InlineKeyboardButton("✅ Yoxla və yarat", callback_data="nr")],
        _abort_row(),
    ])
    await _show(update, f"✅ Əlavə olundu: {escape(last['name'])} × {last['qty']}\n\n{fmt_draft(draft)}", markup)


@guarded
async def add_another(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await _product_page(update, ctx, 0)


@guarded
async def review(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    if not draft["items"]:
        raise BackendError("Sifarişdə məhsul yoxdur.")
    await _show(update, fmt_draft(draft) + "\n\nSifariş qaralama kimi yaradılacaq.", InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yarat", callback_data="ny")],
        [InlineKeyboardButton("➕ Başqa məhsul", callback_data="na")],
        _abort_row(),
    ]))


@guarded
async def create(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    draft = _draft(ctx)
    items = [{"product_id": it["product_id"], "quantity": it["qty"]} for it in draft["items"]]
    order = await _backend(ctx).create_order(draft["customer"]["id"], draft["location"]["id"], items)
    ctx.user_data.pop("draft", None)
    ctx.user_data.pop("await_qty", None)
    await _show(update, "✅ <b>Sifariş yaradıldı</b>\n\n" + fmt_order(order), order_actions(order))


@guarded
async def abort(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("draft", None)
    ctx.user_data.pop("await_qty", None)
    await _show(update, "❎ Sifariş ləğv edildi (heç nə yaradılmadı).", _menu(ctx))


# ---------------------------------------------------------------- open orders ------------------------
async def _list_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE, page: int):
    orders = [o for o in await _backend(ctx).orders() if o["status"] in OPEN_STATUSES]
    orders.sort(key=lambda o: o["created_at"], reverse=True)
    if not orders:
        await _show(update, "📋 Açıq sifariş yoxdur.", InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Yeni sifariş", callback_data="nw")],
            [InlineKeyboardButton("⬅️ Menyu", callback_data="menu")]]))
        return
    rows = [(f"{o['order_number']} · {o['customer']['name']} · {STATUS_AZ.get(o['status'], o['status'])}", f"ov:{o['id']}") for o in orders]
    await _show(update, f"📋 <b>Açıq sifarişlər</b> ({len(orders)})", paged_keyboard(
        rows, page, "olp", [[InlineKeyboardButton("⬅️ Menyu", callback_data="menu")]]))


@guarded
async def order_list(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = update.callback_query.data
    await _list_page(update, ctx, int(data.split(":")[1]) if data.startswith("olp:") else 0)


async def _show_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE, order_id: str, prefix: str = ""):
    order = await _backend(ctx).order(order_id)
    await _show(update, prefix + fmt_order(order), order_actions(order))


@guarded
async def order_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await _show_order(update, ctx, update.callback_query.data.split(":", 1)[1])


@guarded
async def order_action(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    _, code, order_id = update.callback_query.data.split(":")
    be = _backend(ctx)
    back = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Geri", callback_data=f"ov:{order_id}")]])

    if code == "cf":
        await be.order_action(order_id, "confirm")
        await _show_order(update, ctx, order_id, "✅ Təsdiqləndi\n\n")
    elif code == "dp":  # ask first: this takes the goods out of the warehouse stock
        order = await be.order(order_id)
        await _show(update, fmt_order(order) + "\n\n🚚 Mal anbardan çıxarılacaq. Əminsiniz?", InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Bəli, yükləndi", callback_data=f"oa:dy:{order_id}")],
            [InlineKeyboardButton("⬅️ Xeyr", callback_data=f"ov:{order_id}")]]))
    elif code == "dy":
        await be.order_action(order_id, "dispatch")
        await _show_order(update, ctx, order_id, "🚚 Yola salındı\n\n")
    elif code == "lc":
        await be.order_action(order_id, "check-load", {"note": "via Telegram"})
        await _show_order(update, ctx, order_id, "📋 Yük yoxlandı qeydə alındı\n\n")
    elif code == "cx":
        order = await be.order(order_id)
        await _show(update, fmt_order(order) + "\n\n🗑 Sifariş ləğv ediləcək, rezerv buraxılacaq. Əminsiniz?", InlineKeyboardMarkup([
            [InlineKeyboardButton("🗑 Bəli, ləğv et", callback_data=f"oa:cy:{order_id}")],
            [InlineKeyboardButton("⬅️ Xeyr", callback_data=f"ov:{order_id}")]]))
    elif code == "cy":
        await be.order_action(order_id, "cancel")
        await _show_order(update, ctx, order_id, "🗑 Ləğv edildi\n\n")
    elif code == "hi":
        order = await be.order(order_id)
        await _show(update, fmt_events(order, await be.events(order_id)), back)
    else:
        raise BackendError("Naməlum əməliyyat.")
