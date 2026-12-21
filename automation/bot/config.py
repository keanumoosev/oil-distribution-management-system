"""Konfiqurasiya: bütün dəyərlər mühit dəyişənlərindən (.env) oxunur."""
import os
from dataclasses import dataclass, field
from datetime import time
from zoneinfo import ZoneInfo


def _ids(raw: str) -> set[int]:
    return {int(x) for x in raw.replace(" ", "").split(",") if x}


@dataclass(frozen=True)
class Settings:
    bot_token: str = field(default_factory=lambda: os.environ["TELEGRAM_BOT_TOKEN"])
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL",
            "postgresql://admin:adminpassword@db:5432/engine_oil_logistics",
        )
    )
    # Hesabat və xəbərdarlıqların gedəcəyi çatlar (vergüllə ayrılır)
    allowed_chat_ids: set[int] = field(
        default_factory=lambda: _ids(os.environ.get("TELEGRAM_CHAT_IDS", ""))
    )
    low_stock_threshold: int = field(
        default_factory=lambda: int(os.environ.get("LOW_STOCK_THRESHOLD", "20"))
    )
    timezone: ZoneInfo = field(
        default_factory=lambda: ZoneInfo(os.environ.get("TZ", "Asia/Baku"))
    )
    daily_report_time: time = field(
        default_factory=lambda: time.fromisoformat(
            os.environ.get("DAILY_REPORT_TIME", "09:00")
        )
    )
    alert_interval_minutes: int = field(
        default_factory=lambda: int(os.environ.get("ALERT_INTERVAL_MINUTES", "60"))
    )
    state_file: str = field(
        default_factory=lambda: os.environ.get("STATE_FILE", "/data/state.json")
    )
    # Order actions go through the backend API with the bot's own service account (role: employee).
    backend_url: str = field(
        default_factory=lambda: os.environ.get("BACKEND_URL", "http://backend:8000/api/v1")
    )
    api_email: str = field(default_factory=lambda: os.environ.get("BOT_API_EMAIL", ""))
    api_password: str = field(default_factory=lambda: os.environ.get("BOT_API_PASSWORD", ""))
