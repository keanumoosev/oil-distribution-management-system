import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "x")
from bot import orders  # noqa: E402
from bot.api import Backend, BackendError, error_text  # noqa: E402


# ---------------------------------------------------------------- pure helpers -------------------------
def test_page_bounds_clamps():
    assert orders.page_bounds(20, 0) == (0, 6, 0)
    assert orders.page_bounds(20, 3) == (18, 20, 3)
    assert orders.page_bounds(20, 99) == (18, 20, 3)  # too far -> last page
    assert orders.page_bounds(20, -5) == (0, 6, 0)
    assert orders.page_bounds(0, 0) == (0, 0, 0)


def test_paged_keyboard_has_navigation_only_when_needed():
    rows = [(f"c{i}", f"nc:{i}") for i in range(10)]
    first = orders.paged_keyboard(rows, 0, "ncp").inline_keyboard
    assert len(first) == 7 and [b.callback_data for b in first[-1]] == ["ncp:1"]  # 6 items + "next"
    middle = orders.paged_keyboard([(f"c{i}", f"nc:{i}") for i in range(20)], 1, "ncp").inline_keyboard
    assert [b.callback_data for b in middle[-1]] == ["ncp:0", "ncp:2"]
    small = orders.paged_keyboard(rows[:3], 0, "ncp").inline_keyboard
    assert len(small) == 3  # no navigation row


def test_callback_data_fits_telegram_limit():
    uuid = "12345678-1234-1234-1234-123456789012"
    for status in ("draft", "confirmed", "dispatched"):
        kb = orders.order_actions({"id": uuid, "status": status}).inline_keyboard
        for row in kb:
            for b in row:
                assert len(b.callback_data.encode()) <= 64


def test_parse_qty():
    assert orders.parse_qty("5", 10) == 5
    assert orders.parse_qty(" 10 ", 10) == 10
    assert orders.parse_qty("11", 10) is None
    assert orders.parse_qty("0", 10) is None
    assert orders.parse_qty("-3", 10) is None
    assert orders.parse_qty("abc", 10) is None
    assert orders.parse_qty("", 10) is None


def test_order_actions_depend_on_status():
    def codes(status):
        return {b.callback_data.split(":")[1] for row in orders.order_actions({"id": "x" * 36, "status": status}).inline_keyboard
                for b in row if b.callback_data.startswith("oa:")}
    assert codes("draft") == {"cf", "cx", "hi"}
    assert codes("confirmed") == {"dp", "cx", "hi"}
    assert codes("dispatched") == {"lc", "hi"}  # cannot be cancelled once on the road
    assert codes("delivered") == {"hi"}


def test_fmt_order_escapes_html_and_totals():
    order = {"order_number": "ORD-1", "status": "draft", "customer": {"name": "<b>Evil</b> MMC"},
             "items": [{"quantity": 2, "unit_price": "10.50", "product": {"name": "Oil <1L>"}}]}
    text = orders.fmt_order(order)
    assert "<b>Evil</b>" not in text and "&lt;b&gt;Evil&lt;/b&gt;" in text
    assert "Oil &lt;1L&gt; × 2" in text
    assert "10.50 ₼ = 21.00 ₼" in text


def test_fmt_events():
    order = {"order_number": "ORD-1"}
    ev = [{"action": "created", "created_at": "2026-12-21T10:30:00+00:00", "actor": {"full_name": "Bot"}, "note": None},
          {"action": "load_checked", "created_at": "2026-12-21T11:00:00+00:00", "actor": None, "note": "via Telegram"}]
    text = orders.fmt_events(order, ev)
    assert "2026-12-21 10:30" in text and "Yaradıldı" in text and "via Telegram" in text and "sistem" in text


# ---------------------------------------------------------------- backend client ------------------------
def make_backend(handler, email="bot@example.com", password="pw"):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return Backend("http://backend/api/v1", email, password, client=client)


def test_error_text_variants():
    assert error_text(httpx.Response(409, json={"detail": "Insufficient stock"})) == "Insufficient stock"
    assert "quantity" in error_text(httpx.Response(422, json={"detail": [{"loc": ["body", "quantity"], "msg": "bad"}]}))
    assert "500" in error_text(httpx.Response(500, text="boom"))


def test_backend_logs_in_once_and_reuses_token():
    calls = {"login": 0}

    def handler(request: httpx.Request):
        if request.url.path.endswith("/auth/login"):
            calls["login"] += 1
            return httpx.Response(200, json={"access_token": "T1"})
        assert request.headers["authorization"] == "Bearer T1"
        return httpx.Response(200, json=[{"id": "c1"}])

    be = make_backend(handler)
    asyncio.run(be.customers())
    asyncio.run(be.customers())
    assert calls["login"] == 1


def test_backend_relogins_after_401_once():
    state = {"logins": 0, "gets": 0}

    def handler(request: httpx.Request):
        if request.url.path.endswith("/auth/login"):
            state["logins"] += 1
            return httpx.Response(200, json={"access_token": f"T{state['logins']}"})
        state["gets"] += 1
        if request.headers["authorization"] == "Bearer T1":
            return httpx.Response(401, json={"detail": "expired"})
        return httpx.Response(200, json=[])

    be = make_backend(handler)

    async def go():
        return await be.customers()

    assert asyncio.run(go()) == []
    assert state == {"logins": 2, "gets": 2}


def test_backend_error_becomes_readable_message():
    def handler(request: httpx.Request):
        if request.url.path.endswith("/auth/login"):
            return httpx.Response(200, json={"access_token": "T"})
        return httpx.Response(409, json={"detail": "Insufficient stock for product X"})

    be = make_backend(handler)
    with pytest.raises(BackendError) as e:
        asyncio.run(be.order_action("abc", "confirm"))
    assert e.value.message == "Insufficient stock for product X" and e.value.status == 409


def test_backend_bad_service_account_and_unreachable():
    be = make_backend(lambda r: httpx.Response(401, json={"detail": "Incorrect email or password"}))
    with pytest.raises(BackendError, match="service account"):
        asyncio.run(be.orders())

    def down(request):
        raise httpx.ConnectError("refused")
    with pytest.raises(BackendError, match="not reachable"):
        asyncio.run(make_backend(down).orders())


def test_backend_disabled_without_credentials():
    be = make_backend(lambda r: httpx.Response(200, json=[]), email="", password="")
    assert be.enabled is False
    with pytest.raises(BackendError, match="not configured"):
        asyncio.run(be.orders())


# ---------------------------------------------------------------- access control ------------------------
def fake_update(chat_id):
    q = SimpleNamespace(answer=AsyncMock(), edit_message_text=AsyncMock(), data="ol")
    return SimpleNamespace(effective_chat=SimpleNamespace(id=chat_id), callback_query=q, message=None,
                           effective_message=SimpleNamespace(reply_text=AsyncMock()))


def fake_ctx(allowed, backend):
    app = SimpleNamespace(bot_data={"allowed_ids": allowed, "backend": backend, "menu": None})
    return SimpleNamespace(application=app, user_data={})


def test_strangers_get_no_reply_and_no_backend_call():
    backend = SimpleNamespace(orders=AsyncMock(return_value=[]))
    update = fake_update(999)
    asyncio.run(orders.order_list(update, fake_ctx({1, 2}, backend)))
    backend.orders.assert_not_awaited()
    update.callback_query.answer.assert_not_awaited()
    update.callback_query.edit_message_text.assert_not_awaited()


def test_empty_allowed_list_means_nobody():
    backend = SimpleNamespace(orders=AsyncMock(return_value=[]))
    update = fake_update(1)
    asyncio.run(orders.order_list(update, fake_ctx(set(), backend)))
    backend.orders.assert_not_awaited()


def test_backend_error_is_shown_not_raised():
    backend = SimpleNamespace(orders=AsyncMock(side_effect=BackendError("Backend is down")))
    update = fake_update(1)
    asyncio.run(orders.order_list(update, fake_ctx({1}, backend)))  # must not raise
    shown = update.callback_query.edit_message_text.await_args.args[0]
    assert "Backend is down" in shown


def test_unexpected_error_does_not_crash_the_bot():
    backend = SimpleNamespace(orders=AsyncMock(side_effect=RuntimeError("boom")))
    update = fake_update(1)
    asyncio.run(orders.order_list(update, fake_ctx({1}, backend)))  # must not raise
    assert "xəta" in update.callback_query.edit_message_text.await_args.args[0].lower()
