"""Request log: one line per API call (who, what, result, how long).

Goes to stdout, so `docker compose logs backend` shows it. No database table.
Never logged: query string, request body, passwords, tokens.
"""
import logging
import time

from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.security import ALGORITHM

logger = logging.getLogger("app.requests")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

SKIP_PATHS = {"/health"}  # healthcheck runs every few seconds, would flood the log


def _user_from_header(header: str | None) -> str:
    """User id from a VALID token, or '-' (anonymous or bad token)."""
    if not header or not header.lower().startswith("bearer "):
        return "-"
    try:
        payload = jwt.decode(header[7:], settings.SECRET_KEY, algorithms=[ALGORITHM])
        return str(payload.get("sub", "-"))
    except (JWTError, ValueError):
        return "-"


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path in SKIP_PATHS:
            return await call_next(request)
        start = time.perf_counter()
        user = _user_from_header(request.headers.get("authorization"))
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            ms = (time.perf_counter() - start) * 1000
            ip = request.client.host if request.client else "-"
            level = logging.WARNING if status >= 400 else logging.INFO
            logger.log(level, "%s %s -> %s %.0fms user=%s ip=%s",
                       request.method, request.url.path, status, ms, user, ip)
