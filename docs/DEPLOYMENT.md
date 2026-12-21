# Deployment: two Ubuntu VMs + Cloudflare (course assignment, variant 1)

```
User ──HTTPS──> Cloudflare (DNS + TLS + proxy)
                    │  Cloudflare Tunnel (outbound connection from VM1)
                    ▼
        VM1 (app server)                           VM2 (database server)
        ├─ cloudflared  (tunnel client)            └─ postgres:15  :5432
        ├─ telegram_bot (reads stock from VM2, orders via the backend API) ──> Telegram
        ├─ frontend     nginx :80  ── /api ──┐        ▲  only VM1's Tailscale IP may connect
        └─ backend      FastAPI :8000 <──────┘        │
                         └──── PostgreSQL over Tailscale (private WireGuard network) ──┘
Code: GitHub ──git clone / git pull──> VM1 (and VM2 for the compose file)
```

Full diagram (web + bot + Cloudflare + Tailscale + GitHub): `docs/architecture.png` (source `docs/architecture.svg`). Older: `docs/architecture-web.png`.

## Why each piece exists
| Piece | Why |
|---|---|
| **VM1** | Runs the code (frontend + backend containers). Gets the code from Git. |
| **VM2** | Runs only PostgreSQL, so the data is separated from the app and not reachable from the internet. |
| **telegram_bot (on VM1)** | The course's automation part: daily report, low-stock alerts and order buttons in Telegram. It answers only the chats in `TELEGRAM_CHAT_IDS`, and `restart: always` keeps it alive after errors and reboots. |
| **Docker + compose** | The same containers run on every machine. `restart: always` brings them back after a reboot. |
| **nginx (inside the frontend container)** | Serves the React files and forwards `/api/...` to the backend, so the whole site has ONE address. |
| **Cloudflare Tunnel** | VM1 opens an outbound connection to Cloudflare. No inbound port is open on VM1, and Cloudflare provides the HTTPS certificate. |
| **Tailscale** | A private encrypted network between the two machines, so they can talk even when they sit on different Wi-Fi networks (the VMs are our own laptops). Its addresses (100.x.y.z) exist only inside our private network. |
| **pg_hba.conf + bind address on VM2** | The database is published only on VM2's Tailscale IP, and PostgreSQL itself accepts only VM1's Tailscale IP. Everyone else is refused. (A `ufw` rule would NOT help here: Docker-published ports bypass `ufw`.) |

## 0. Needed before you start
- Two Ubuntu VMs that can reach each other. If they are not on the same network (our laptops are not), install **Tailscale** on both, signed in to the **same account**:
  ```bash
  curl -fsSL https://tailscale.com/install.sh | sh
  sudo tailscale up            # open the printed link and log in (same account on both machines)
  tailscale ip -4              # this machine's 100.x.y.z address: write down VM1's and VM2's
  tailscale ping OTHER_VM_IP   # must answer
  ```
  Tailscale starts at boot by itself. Use the Tailscale addresses everywhere below that says "private IP".
- A domain whose DNS is managed by Cloudflare (see section 4).
- A GitHub repo with this code (already done).

## 1. VM2 (database)
```bash
# Docker
curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER      # log out and in again

git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system/deploy/vm2
cp .env.example .env && nano .env      # VM2_PRIVATE_IP = VM2's Tailscale IP, and a strong POSTGRES_PASSWORD
nano pg_hba.conf                       # the last line must be VM1's Tailscale IP (tailscale ip -4 on VM1)
docker compose up -d
docker compose ps                      # db should be "healthy"
```
The database is protected by two things inside this setup: it is published only on VM2's Tailscale IP, and `pg_hba.conf` accepts only VM1.
`ufw` is NOT one of them: Docker publishes ports around `ufw`, so a `ufw allow from ...` rule would give a false sense of safety.
Optional third wall that Docker does honour (lost on reboot unless saved with `iptables-persistent`):
```bash
sudo iptables -I DOCKER-USER -p tcp --dport 5432 ! -s VM1_TAILSCALE_IP -j DROP
```
Daily backup (extra): `crontab -e` and add `0 3 * * * /home/USER/oil-distribution-management-system/deploy/vm2/backup.sh`.

## 2. VM1 (application)
```bash
curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER      # log out and in again

git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system/deploy/vm1
cp .env.example .env && nano .env      # VM2_DB_HOST = VM2's Tailscale IP, same DB password, SECRET_KEY, CORS_ORIGINS, tunnel token,
                                       # TELEGRAM_BOT_TOKEN (from @BotFather) and TELEGRAM_CHAT_IDS (write /start to the bot to see your id)
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8000/health      # {"status":"ok"}
```
Test the database link from VM1: `docker compose logs backend | tail` must show the migrations ran with no connection error.
Test the lock: from a machine that is not VM1 (for example your phone on mobile data or a laptop outside Tailscale), `nc -vz VM2_TAILSCALE_IP 5432` must FAIL,
and a Tailscale device other than VM1 must get `no pg_hba.conf entry`.

Create the first admin (the password goes in a shell variable, not in files):
```bash
docker compose exec backend python scripts/create_admin.py --email you@example.com --password 'A-STRONG-PASSWORD'
```

Create the bot's own backend account once (role employee; it lets the order buttons work). Put the same email and password in `.env`
as `BOT_API_EMAIL` / `BOT_API_PASSWORD`, then `docker compose up -d` so the bot picks them up:
```bash
docker compose exec backend python scripts/create_admin.py --email oil-bot@company.az --password 'A-STRONG-PASSWORD' --name 'Telegram Bot' --role employee
docker compose logs --tail=20 telegram_bot       # must show the bot running, no traceback
```
Without these two lines the bot still works, but read-only (reports and alerts, no order buttons).

### Update after a code change
```bash
cd ~/oil-distribution-management-system && git pull && cd deploy/vm1 && docker compose up -d --build
```

## 3. Reboot test (the teacher will ask)
`sudo reboot` on each VM. After it comes back, `docker compose ps` shows everything running again (backend, frontend, cloudflared **and telegram_bot**), with no manual start.
Docker starts on boot and every service has `restart: always`.
On VM2, check that the database came back **and** that VM1 reconnected: the database is published on the Tailscale IP, so it only starts
once Tailscale is up. If `docker compose ps` shows `db` restarting after a reboot, run `tailscale ip -4` to confirm the address, then
`docker compose up -d` again, and tell the team (the fallback is to publish on `0.0.0.0` and rely on `pg_hba.conf` plus the iptables rule above).

## 4. Cloudflare: domain, DNS, tunnel, HTTPS
1. **Domain to Cloudflare.** Add your domain in Cloudflare ("Add a site"). At your registrar, change the nameservers to the two Cloudflare gives you. From then on Cloudflare answers DNS for the domain.
2. **Create the tunnel.** Cloudflare dashboard -> Zero Trust -> Networks -> Tunnels -> Create tunnel (Cloudflared). Copy the **token** into `deploy/vm1/.env` as `CLOUDFLARE_TUNNEL_TOKEN`, then `docker compose up -d` on VM1.
3. **Public hostname.** In the tunnel, add a public hostname: subdomain `app`, your domain, service type **HTTP**, URL `frontend:80`.
   Cloudflare creates the DNS record for you.
4. **HTTPS.** Cloudflare -> SSL/TLS -> mode **Full**. The browser connection is HTTPS with a Cloudflare certificate. Turn on "Always Use HTTPS".
5. Open `https://app.your-domain` : the login page loads, and API calls go to `/api/v1/...` on the same address.

### DNS records: what and why (be ready to explain)
| Record | Name | Value | Proxy | Why |
|---|---|---|---|---|
| **CNAME** (created by the tunnel) | `app` | `<tunnel-id>.cfargotunnel.com` | Proxied (orange cloud) | Points the subdomain at the tunnel. Proxied means visitors reach Cloudflare, never VM1's real IP. |
| **CNAME** (optional) | `www` | `app.your-domain` | Proxied | An alias, so a second name gives the same site. |
| **A** (only if you do NOT use the tunnel) | `app` | VM1's PUBLIC IP | Proxied | Name -> IPv4 address. Needs ports 80/443 open on VM1, which is why the tunnel is safer. |
| **TXT** (optional) | `@` | any text | n/a | Used for ownership verification (for example email or search consoles). |

Difference to say out loud: **A** maps a name to an IP address; **CNAME** maps a name to another name; **proxied** means Cloudflare sits in front and hides the origin.

## 5. Secrets rules
- `.env` files are never committed (they are in `.gitignore`); `.env.example` files are.
- The tunnel token, database password, `SECRET_KEY` and bot token live only in `.env` on the VMs.

### Before the site goes public (checklist)
- **Never run `seed_synthetic_data.py` on VM2.** It creates demo accounts (`admin@company.az`, `samir@courier.az`). It no longer has fixed
  passwords (random ones, or `SEED_*_PASSWORD`), but the e-mails are public. Create real accounts with `create_admin.py` instead.
- **Already ran the seed, or restored a dump that has those accounts?** Create your own admin first, then switch the demo ones off
  (they can no longer log in; their orders keep their names). The script refuses to remove the last active admin:
  ```bash
  docker compose exec backend python scripts/deactivate_users.py --dry-run
  docker compose exec backend python scripts/deactivate_users.py
  ```
- **The old `Admin Manager` account** had a password that was once committed to GitHub history. Deactivate it the same way
  (`deactivate_users.py its@email`) or reset it with `create_admin.py`.
- Check the list of users in the web app or database: only people who should log in are active.

## 6. Troubleshooting
| Symptom | Check |
|---|---|
| Backend restarts in a loop | `docker compose logs backend`: wrong `VM2_DB_HOST`/password, Tailscale is down on one side (`tailscale status`), or `pg_hba.conf` on VM2 does not list VM1's current Tailscale IP. |
| `db` will not start on VM2: "cannot assign requested address" | `VM2_PRIVATE_IP` is not VM2's current Tailscale IP, or Tailscale is not up yet. Check `tailscale ip -4`. |
| Bot silent | `docker compose logs telegram_bot`: wrong `TELEGRAM_BOT_TOKEN`, your chat id is not in `TELEGRAM_CHAT_IDS` (the bot ignores other chats on purpose), or the database is unreachable (see the first row). |
| Site shows Cloudflare error 502/1033 | `docker compose logs cloudflared`: wrong token, or the public hostname URL is not `frontend:80`. |
| Login says network error | `CORS_ORIGINS` must be exactly `https://app.your-domain`. Rebuild with `docker compose up -d --build`. |
| `permission denied` stopping a container (snap Docker) | `sudo snap restart docker`. |
