# Deployment: two Ubuntu VMs + Cloudflare (course assignment, variant 1)

```
User ──HTTPS──> Cloudflare (DNS + TLS + proxy)
                    │  Cloudflare Tunnel (outbound connection from VM1)
                    ▼
        VM1 (app server)                           VM2 (database server)
        ├─ cloudflared  (tunnel client)            └─ postgres:15  :5432
        ├─ frontend     nginx :80  ── /api ──┐        ▲  only VM1's IP may connect
        └─ backend      FastAPI :8000 <──────┘        │
                         └────────── PostgreSQL ──────┘
Code: GitHub ──git clone / git pull──> VM1 (and VM2 for the compose file)
```

Diagram file: `docs/architecture-web.png` (source `docs/architecture-web.svg`).

## Why each piece exists
| Piece | Why |
|---|---|
| **VM1** | Runs the code (frontend + backend containers). Gets the code from Git. |
| **VM2** | Runs only PostgreSQL, so the data is separated from the app and not reachable from the internet. |
| **Docker + compose** | The same containers run on every machine. `restart: always` brings them back after a reboot. |
| **nginx (inside the frontend container)** | Serves the React files and forwards `/api/...` to the backend, so the whole site has ONE address. |
| **Cloudflare Tunnel** | VM1 opens an outbound connection to Cloudflare. No inbound port is open on VM1, and Cloudflare provides the HTTPS certificate. |
| **Firewall (ufw) on VM2** | Only VM1's IP may reach port 5432. Everyone else is dropped. |

## 0. Needed before you start
- Two Ubuntu VMs that can reach each other (same private network). Write down VM1's and VM2's private IPs.
- A domain whose DNS is managed by Cloudflare (see section 4).
- A GitHub repo with this code (already done).

## 1. VM2 (database)
```bash
# Docker
curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER      # log out and in again

git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system/deploy/vm2
cp .env.example .env && nano .env      # set VM2_PRIVATE_IP, and a strong POSTGRES_PASSWORD
docker compose up -d
docker compose ps                      # db should be "healthy"

# Firewall: SSH stays open, database only from VM1
sudo ufw allow OpenSSH
sudo ufw allow from VM1_PRIVATE_IP to any port 5432 proto tcp
sudo ufw enable
sudo ufw status
```
Daily backup (extra): `crontab -e` and add `0 3 * * * /home/USER/oil-distribution-management-system/deploy/vm2/backup.sh`.

## 2. VM1 (application)
```bash
curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER      # log out and in again

git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system/deploy/vm1
cp .env.example .env && nano .env      # VM2_DB_HOST, same DB password, SECRET_KEY, CORS_ORIGINS, tunnel token
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8000/health      # {"status":"ok"}
```
Test the database link from VM1: `docker compose logs backend | tail` must show the migrations ran with no connection error.
Test the lock: from your own laptop, `nc -vz VM2_IP 5432` must FAIL.

Create the first admin (the password goes in a shell variable, not in files):
```bash
docker compose exec backend python scripts/create_admin.py --email you@example.com --password 'A-STRONG-PASSWORD'
```

### Update after a code change
```bash
cd ~/oil-distribution-management-system && git pull && cd deploy/vm1 && docker compose up -d --build
```

## 3. Reboot test (the teacher will ask)
`sudo reboot` on each VM. After it comes back, `docker compose ps` shows everything running again, with no manual start.
Docker starts on boot and every service has `restart: always`.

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
- The tunnel token, database password and `SECRET_KEY` live only in `.env` on the VMs.

## 6. Troubleshooting
| Symptom | Check |
|---|---|
| Backend restarts in a loop | `docker compose logs backend`: wrong `VM2_DB_HOST`/password, or the VM2 firewall blocks VM1. |
| Site shows Cloudflare error 502/1033 | `docker compose logs cloudflared`: wrong token, or the public hostname URL is not `frontend:80`. |
| Login says network error | `CORS_ORIGINS` must be exactly `https://app.your-domain`. Rebuild with `docker compose up -d --build`. |
| `permission denied` stopping a container (snap Docker) | `sudo snap restart docker`. |
