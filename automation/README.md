# 🛢 Oil Stock Bot — Telegram avtomatlaşdırma

**Problem:** Anbardar/menecer hər səhər veb panelə girib stok və sifarişlərə baxmalı idi, az qalan məhsulu
gec görürdü. **Həll:** bot bazanı özü yoxlayır və Telegram-a yazır.

| Funksiya | Necə işləyir |
|---|---|
| 📊 Günlük hesabat | Hər gün 09:00 (Asia/Baku) avtomatik gəlir |
| 🚨 Az qalıq xəbərdarlığı | Hər 60 dəq. yoxlayır, **yalnız yeni** az qalanlar üçün yazır (spam yoxdur) |
| 🔘 Düyməli menyu | `/start` → 📦 Anbar, ⚠️ Az qalanlar, 🧾 Sifarişlər, 🚚 Çatdırılmalar, 📊 Tam hesabat, 🔄 Yenilə |
| 🔒 Giriş nəzarəti | Yalnız `TELEGRAM_CHAT_IDS`-dəki istifadəçilər |

## Quraşdırma (Ubuntu VM)
```bash
# 1) Docker
curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER   # sonra yenidən daxil olun

# 2) Kod
git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system

# 3) Bot tokeni: Telegram-da @BotFather → /newbot → token
cp automation/.env.example automation/.env && nano automation/.env

# 4) İşə sal (restart: unless-stopped → VM restart olsa belə özü qalxır)
docker compose up -d --build
docker compose logs -f telegram_bot
```
**Chat ID tapmaq:** `TELEGRAM_CHAT_IDS`-i boş qoyub botu işə salın, `/start` yazın — bot ID-nizi göstərəcək;
onu `.env`-ə yazıb `docker compose up -d telegram_bot` edin.

## CI/CD (GitHub Actions)
`push → main`: **test** (pytest) → **build & push** (GHCR) → **deploy** (SSH ilə VM-də `docker compose pull && up -d`).
Repo → Settings → Secrets: `VM_HOST`, `VM_USER`, `VM_SSH_KEY`.

## Test
```bash
cd automation && pip install -r requirements.txt && TELEGRAM_BOT_TOKEN=x pytest -q
```

## Arxitektura
Bax: `docs/architecture-automation.png`. İstifadə olunan API-lər: **Telegram Bot API** (long polling + sendMessage + inline keyboard),
**PostgreSQL** (yalnız SELECT).
