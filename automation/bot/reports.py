"""Verilənləri Telegram (HTML) mesajına çevirir."""
from html import escape
from datetime import datetime

STATUS_AZ = {
    "draft": "Qaralama", "confirmed": "Təsdiqlənib", "allocated": "Ayrılıb",
    "dispatched": "Yoldadır", "delivered": "Çatdırılıb", "cancelled": "Ləğv edilib",
    "pending": "Gözləyir", "assigned": "Kuryer təyin edilib",
    "picked_up": "Götürülüb", "in_transit": "Yolda",
}


def money(x) -> str:
    return f"{float(x or 0):,.2f} ₼".replace(",", " ")


def fmt_stock(rows: list[dict]) -> str:
    if not rows:
        return "📦 <b>Anbar qalığı</b>\nMəlumat yoxdur."
    out = ["📦 <b>Anbar qalığı</b>"]
    tot_v = 0.0
    for r in rows:
        avail = int(r["physical"] or 0) - int(r["reserved"] or 0)
        tot_v += float(r["value"] or 0)
        out.append(
            f"\n🏭 <b>{escape(r['location'])}</b>\n"
            f"   Çeşid: {r['skus']} | Fiziki: {int(r['physical'])} | "
            f"Rezerv: {int(r['reserved'])} | Mövcud: {avail}\n"
            f"   Dəyər: {money(r['value'])}"
        )
    out.append(f"\n💰 <b>Ümumi dəyər:</b> {money(tot_v)}")
    return "\n".join(out)


def fmt_low_stock(rows: list[dict], threshold: int, limit: int = 25) -> str:
    if not rows:
        return f"✅ Bütün məhsullar normaldır (mövcud qalıq > {threshold})."
    out = [f"⚠️ <b>Az qalan məhsullar</b> (mövcud ≤ {threshold}): {len(rows)} ədəd\n"]
    for r in rows[:limit]:
        icon = "🔴" if int(r["available"]) <= 0 else "🟠"
        out.append(
            f"{icon} <code>{escape(r['sku'])}</code> {escape(r['name'])}\n"
            f"     📍 {escape(r['location'])} — mövcud: <b>{int(r['available'])}</b> "
            f"(fiziki {int(r['physical'])}, rezerv {int(r['reserved'])})"
        )
    if len(rows) > limit:
        out.append(f"\n… və daha {len(rows) - limit} məhsul.")
    return "\n".join(out)


def fmt_orders_today(rows: list[dict]) -> str:
    if not rows:
        return "🧾 <b>Bugünkü sifarişlər</b>\nBu gün sifariş yoxdur."
    n = sum(int(r["orders"]) for r in rows)
    total = sum(float(r["total"]) for r in rows)
    out = ["🧾 <b>Bugünkü sifarişlər</b>"]
    for r in rows:
        out.append(
            f"• {STATUS_AZ.get(r['status'], r['status'])}: {int(r['orders'])} "
            f"({money(r['total'])})"
        )
    out.append(f"\n<b>Cəmi:</b> {n} sifariş, {money(total)}")
    return "\n".join(out)


def fmt_deliveries(rows: list[dict]) -> str:
    if not rows:
        return "🚚 <b>Aktiv çatdırılmalar</b>\nHazırda aktiv çatdırılma yoxdur."
    out = [f"🚚 <b>Aktiv çatdırılmalar</b> ({len(rows)})\n"]
    for r in rows:
        out.append(
            f"• <code>{escape(r['order_number'])}</code> — {escape(r['customer'])}\n"
            f"     {STATUS_AZ.get(r['status'], r['status'])} | "
            f"Kuryer: {escape(r['courier'] or '—')}"
        )
    return "\n".join(out)


def fmt_daily(stock, low, orders, deliveries, threshold, now: datetime) -> str:
    head = f"📊 <b>Günlük hesabat — {now:%d.%m.%Y %H:%M}</b>\n"
    parts = [head, fmt_orders_today(orders), fmt_low_stock(low, threshold, 10),
             fmt_deliveries(deliveries[:10]), fmt_stock(stock)]
    return "\n\n".join(parts)
