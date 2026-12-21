"""Manual end-to-end check of the bot's backend client against a TEST backend (not part of the pytest run).

    docker run --rm --network <compose network> -e BACKEND_URL=http://tmp_backend_test:8000/api/v1 \
        -e BOT_API_EMAIL=... -e BOT_API_PASSWORD=... -v "$PWD":/w -w /w python:3.11-slim \
        sh -c "pip install -q -r requirements.txt && python tests/live_flow_check.py"

Order 1: confirm then cancel (stock released). Order 2: confirm, dispatch, load check, history.
"""
import asyncio
import os

from bot.api import Backend, BackendError


async def main() -> None:
    be = Backend(os.environ["BACKEND_URL"], os.environ["BOT_API_EMAIL"], os.environ["BOT_API_PASSWORD"])

    customers = await be.customers()
    stock = [r for r in await be.inventory() if r["available_quantity"] >= 2]
    print(f"customers visible to the bot: {len(customers)}; stock lines with 2+ available: {len(stock)}")
    row = stock[0]
    before = row["available_quantity"]

    order = await be.create_order(customers[0]["id"], row["location_id"], [{"product_id": row["product_id"], "quantity": 2}])
    print("created:", order["order_number"], order["status"])

    # 1) confirm, then cancel: the reserved stock must come back
    order = await be.order_action(order["id"], "confirm")
    print("confirmed ->", order["status"])
    order = await be.order_action(order["id"], "cancel")
    print("cancelled ->", order["status"])
    after = next(r for r in await be.inventory() if r["id"] == row["id"])["available_quantity"]
    print(f"available stock before={before} after-cancel={after} (must be equal)")
    assert before == after

    # 2) confirm, dispatch (goods leave), warehouse load check, history
    order = await be.create_order(customers[0]["id"], row["location_id"], [{"product_id": row["product_id"], "quantity": 1}])
    order = await be.order_action(order["id"], "confirm")
    try:
        await be.order_action(order["id"], "check-load", {"note": "via Telegram"})
    except BackendError as e:
        print("load check before dispatch is refused (expected):", e.status, e.message)
    order = await be.order_action(order["id"], "dispatch")
    print("dispatched ->", order["status"])
    order = await be.order_action(order["id"], "check-load", {"note": "via Telegram"})
    print("load checked ->", order["status"])
    try:
        await be.order_action(order["id"], "deliver")
    except BackendError as e:
        print("deliver is refused for the bot (expected):", e.status)
    events = await be.events(order["id"])
    print("history:", [e["action"] for e in events], "| actor:", events[0]["actor"]["full_name"])

    # stock is checked when the order is confirmed: the refusal must come back as a readable message, not a crash
    big = await be.create_order(customers[0]["id"], row["location_id"], [{"product_id": row["product_id"], "quantity": 10**6}])
    try:
        await be.order_action(big["id"], "confirm")
        print("UNEXPECTED: confirm accepted a huge order")
    except BackendError as e:
        print("confirm with too much stock ->", e.status, e.message)
    await be.order_action(big["id"], "cancel")  # tidy up the draft


asyncio.run(main())
