#!/bin/sh
# Daily database backup (extra credit: "automatic backup").
# Keeps dumps younger than 7 days in deploy/vm2/backups.
# Install on VM2:  crontab -e   and add:   0 3 * * * /home/USER/engine-oil-logistics/deploy/vm2/backup.sh
set -eu
cd "$(dirname "$0")"
mkdir -p backups
set -a; . ./.env; set +a
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "backups/oil_$(date +%F).sql.gz"
find backups -name 'oil_*.sql.gz' -mtime +7 -delete
