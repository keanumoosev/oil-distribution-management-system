"""Spam-ın qarşısını almaq üçün: artıq xəbər verilmiş az-qalıq SKU-ları yadda saxlayır."""
import json
import os


def load(path: str) -> set[str]:
    try:
        with open(path, encoding="utf-8") as f:
            return set(json.load(f).get("alerted", []))
    except (FileNotFoundError, ValueError):
        return set()


def save(path: str, alerted: set[str]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"alerted": sorted(alerted)}, f)


def new_alerts(rows: list[dict], already: set[str]) -> tuple[list[dict], set[str]]:
    """Yalnız yeni az qalan (sku@location) açarlarını qaytarır; düzəlmişləri siyahıdan silir."""
    keys = {f"{r['sku']}@{r['location']}" for r in rows}
    fresh = [r for r in rows if f"{r['sku']}@{r['location']}" not in already]
    return fresh, keys
