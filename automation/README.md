# 🛢 Oil Stock Bot — Telegram avtomatlaşdırma

**Problem:** Anbardar/menecer hər səhər veb panelə girib stok və sifarişlərə baxmalı idi, az qalan məhsulu
gec görürdü. **Həll:** bot bazanı özü yoxlayır və Telegram-a yazır.

| Funksiya | Necə işləyir |
|---|---|
| 📊 Günlük hesabat | Hər gün 09:00 (Asia/Baku) avtomatik gəlir |
| 🚨 Az qalıq xəbərdarlığı | Hər 60 dəq. yoxlayır, **yalnız yeni** az qalanlar üçün yazır (spam yoxdur) |
| 🔘 Düyməli menyu | `/start` → 📦 Anbar, ⚠️ Az qalanlar, 🧾 Sifarişlər, 🚚 Çatdırılmalar, 📊 Tam hesabat, 🔄 Yenilə |
| ➕ Sifariş yaratmaq | Düymələrlə: müştəri → anbar → məhsul → miqdar (düymə və ya rəqəm yaz) → yoxla → yarat |
| 📋 Açıq sifarişlər | Siyahı, ✅ Təsdiqlə, 🚚 Yükləndi (yola sal), 📋 Yük yoxlandı, 🗑 Ləğv et, 📜 Tarixçə |
| 🔒 Giriş nəzarəti | Yalnız `TELEGRAM_CHAT_IDS`-dəki istifadəçilər; yadlara cavab verilmir |
| 🛡 Dayanıqlıq | Xəta olsa bot dayanmır (xəta idarəçisi + `restart: unless-stopped`) |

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
**Chat ID tapmaq:** bot yad adamlara cavab vermir (təhlükəsizlik). Botu işə salıb ona `/start` yazın, sonra `docker compose logs telegram_bot | grep Unauthorized` əmri `chat_id=...` göstərəcək. Həmin ID-ni `TELEGRAM_CHAT_IDS`-ə yazıb `docker compose up -d telegram_bot` edin. `TELEGRAM_CHAT_IDS` boşdursa bot **heç kimə** cavab vermir və heç nə göndərmir.

## Sifariş əməliyyatları necə işləyir
Bot bazaya **yazmır**. Yaratmaq, təsdiqləmək, ləğv etmək backend API ilə gedir, ona görə veb saytdakı bütün qaydalar (anbar rezervi, status ardıcıllığı, tarixçə) eynən işləyir. Bot öz xidmət hesabı ilə (rol: `employee`) daxil olur: `BOT_API_EMAIL` / `BOT_API_PASSWORD` (`automation/.env.example`-a bax). Bu hesabın icazəsi məhduddur: çatdırılmanı (`deliver`) təsdiqləyə bilmir, bunu kuryer edir.
- Sifariş **silinmir**, ləğv edilir (tarixçə qalır). Yola düşmüş sifariş ləğv edilə bilməz.
- Bütün əməliyyatlar sifariş tarixçəsində "Telegram Bot" adı ilə görünür.
- Yalnız `TELEGRAM_CHAT_IDS`-dəki istifadəçilər bu düymələri görür.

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
