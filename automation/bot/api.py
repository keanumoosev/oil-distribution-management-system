"""Backend API client for the bot's write actions (create / confirm / cancel orders ...).

The bot never writes to the database itself: every change goes through the backend API, so all business rules
(stock reservation, permissions, status flow) and the audit log (order_events) apply exactly as in the web app.
The bot signs in with its own service account (role: employee), configured by BOT_API_EMAIL / BOT_API_PASSWORD.
"""
import logging
from typing import Any, Optional

import httpx

log = logging.getLogger("oil-bot.api")


class BackendError(Exception):
    """A readable error for the user (already in plain text)."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.status = status


def error_text(response: httpx.Response) -> str:
    """Turn a FastAPI error body into one readable line."""
    try:
        detail = response.json().get("detail")
    except Exception:
        detail = None
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail:
        return "; ".join(f"{'.'.join(str(p) for p in d.get('loc', [])[1:])}: {d.get('msg', '')}".strip(": ") for d in detail)
    return f"Server error ({response.status_code})"


class Backend:
    def __init__(self, base_url: str, email: str, password: str, client: Optional[httpx.AsyncClient] = None):
        self.base_url = base_url.rstrip("/")
        self.email = email
        self.password = password
        self._client = client or httpx.AsyncClient(timeout=15)
        self._token: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return bool(self.email and self.password)

    async def _login(self) -> None:
        try:
            r = await self._client.post(f"{self.base_url}/auth/login", data={"username": self.email, "password": self.password})
        except httpx.HTTPError as e:
            log.warning("Backend unreachable: %s", e)
            raise BackendError("Backend is not reachable right now. Try again in a minute.") from e
        if r.status_code != 200:
            log.error("Bot service account login failed (HTTP %s)", r.status_code)
            raise BackendError("The bot's service account cannot sign in. Check BOT_API_EMAIL / BOT_API_PASSWORD.", r.status_code)
        self._token = r.json()["access_token"]

    async def request(self, method: str, path: str, **kwargs) -> Any:
        if not self.enabled:
            raise BackendError("Order actions are not configured (BOT_API_EMAIL / BOT_API_PASSWORD are empty).")
        if not self._token:
            await self._login()
        for attempt in (1, 2):
            try:
                r = await self._client.request(method, f"{self.base_url}{path}", headers={"Authorization": f"Bearer {self._token}"}, **kwargs)
            except httpx.HTTPError as e:
                log.warning("Backend request failed: %s", e)
                raise BackendError("Backend is not reachable right now. Try again in a minute.") from e
            if r.status_code == 401 and attempt == 1:  # token expired: sign in again once
                await self._login()
                continue
            if r.status_code >= 400:
                raise BackendError(error_text(r), r.status_code)
            return r.json() if r.content else None

    # ---- the few calls the bot needs ------------------------------------------------------
    async def customers(self) -> list[dict]:
        return await self.request("GET", "/customers")

    async def inventory(self) -> list[dict]:
        return await self.request("GET", "/inventory")

    async def orders(self) -> list[dict]:
        return await self.request("GET", "/orders")

    async def order(self, order_id: str) -> dict:
        for o in await self.orders():
            if o["id"] == order_id:
                return o
        raise BackendError("Order not found.", 404)

    async def create_order(self, customer_id: str, location_id: str, items: list[dict]) -> dict:
        return await self.request("POST", "/orders", json={"customer_id": customer_id, "source_location_id": location_id, "items": items})

    async def order_action(self, order_id: str, action: str, body: Optional[dict] = None) -> dict:
        """action: confirm | dispatch | cancel | check-load"""
        return await self.request("POST", f"/orders/{order_id}/{action}", json=body)

    async def events(self, order_id: str) -> list[dict]:
        return await self.request("GET", f"/orders/{order_id}/events")
