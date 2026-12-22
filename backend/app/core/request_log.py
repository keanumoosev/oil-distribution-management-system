"""Per-request context and the middleware that audits rejected write requests.

Nothing here ever reads a request body, a query string or a header value other than the
bearer token's subject, so passwords and tokens can never reach the audit log.
"""
import logging
import uuid
from contextvars import ContextVar
from typing import Optional, TypedDict

from jose import jwt
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.security import ALGORITHM

logger = logging.getLogger("oil.audit")

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
LOGIN_PATH = "/api/v1/auth/login"


class RequestContext(TypedDict):
    method: str
    path: str
    ip: str


request_context: ContextVar[Optional[RequestContext]] = ContextVar("request_context", default=None)


def _client_ip(scope: Scope) -> str:
    client = scope.get("client")
    return (client[0] if client else "")[:45]


def _actor_from_headers(scope: Scope):
    """Returns (user_id, email) from a valid bearer token, else (None, None). Never raises."""
    from app.db.session import SessionLocal
    from app.models.models import User

    token = None
    for key, value in scope.get("headers", []):
        if key == b"authorization":
            parts = value.decode("latin-1").split(" ", 1)
            if len(parts) == 2 and parts[0].lower() == "bearer":
                token = parts[1].strip()
            break
    if not token:
        return None, None
    try:
        user_id = uuid.UUID(jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])["sub"])
    except Exception:
        return None, None
    with SessionLocal() as db:
        user = db.get(User, user_id)
        return (user.id, user.email) if user else (None, None)


def _store_rejected(scope: Scope, ctx: RequestContext, status_code: int) -> None:
    from app.db.session import SessionLocal
    from app.models.models import AuditLog

    actor_id, actor_email = _actor_from_headers(scope)
    with SessionLocal() as db:
        db.add(AuditLog(
            actor_id=actor_id, actor_email=actor_email,
            action="request_rejected", entity_type="request", entity_id=None,
            summary=f"{ctx['method']} {ctx['path']} -> {status_code}"[:255],
            details=None, method=ctx["method"], path=ctx["path"], status_code=status_code, ip=ctx["ip"],
        ))
        db.commit()


class AuditRequestMiddleware:
    """Pure ASGI middleware: sets request_context and records rejected write requests."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        ctx: RequestContext = {
            "method": scope["method"][:10],
            "path": scope["path"][:255],
            "ip": _client_ip(scope),
        }
        token = request_context.set(ctx)
        status_holder = {"code": 0}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            request_context.reset(token)

        code = status_holder["code"]
        if ctx["method"] in WRITE_METHODS and code >= 400 and ctx["path"] != LOGIN_PATH:
            try:
                await run_in_threadpool(_store_rejected, scope, ctx, code)
            except Exception:  # auditing must never break a request
                logger.exception("could not store rejected-request audit row")
