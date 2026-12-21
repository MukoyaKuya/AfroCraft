# Ujuzi.Space VPS Deployment

This deployment runs Django/Daphne, Celery worker and beat, Flower, PostgreSQL,
PgBouncer, Redis, ClamAV and Caddy on one VPS (`compose.vps.yml`). Caddy
automatically provisions and renews HTTPS and serves static/media files.


## Recommended Server

Start with Ubuntu 24.04 LTS, 4 vCPU, 8 GB RAM, and at least 80 GB SSD. A 4 GB
server can run the stack at low traffic, but builds and background jobs leave
little headroom. Choose a region near Kenya, such as Europe or the Middle East,
and enable provider snapshots.

For higher traffic targets (about 400 concurrent sessions and 1000+ active
users), use at least 8 vCPU and 16 GB RAM, then tune these environment values:

- `WEB_CONCURRENCY=6`
- `PGBOUNCER_MAX_CLIENT_CONN=600`
- `PGBOUNCER_DEFAULT_POOL_SIZE=80`

If you need additional headroom, scale web replicas horizontally:

```bash
docker compose --env-file .env.vps -f compose.vps.yml up -d --scale web=2
```

After each capacity change, run load tests and monitor `/ready/`, response
latency, database saturation, and worker queue lag.

## 1. Prepare DNS

Create `A` records for the root domain and `www`, both pointing to the VPS
public IPv4 address. HTTPS cannot be issued until DNS resolves to the server.

## 2. Install Docker

Log in to the VPS as a sudo-enabled user, install Docker Engine and the Docker
Compose plugin from Docker's official Ubuntu repository, then allow inbound
SSH, HTTP, and HTTPS only:

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 443/udp
sudo ufw enable
```

## 3. Configure Ujuzi.Space

```bash
git clone <repository-url> ujuzi-space
cd ujuzi-space
cp .env.vps.example .env.vps
chmod 600 .env.vps
```

Edit `.env.vps`. Replace every `CHANGE_ME`, set `DOMAIN` without `https://`,
and update the M-Pesa callback URL. Generate the database password with
hexadecimal output so it is safe inside `DATABASE_URL`, and generate application
secrets with:

```bash
openssl rand -hex 32
openssl rand -base64 48
```

## 4. Launch

`compose.vps.yml` does not build locally; it pulls the image promoted by the CD
workflow. Export the image reference first:

```bash
export UJUZI_IMAGE=ghcr.io/<owner>/ujuzi-space
export IMAGE_TAG=sha-abc1234
docker compose --env-file .env.vps -f compose.vps.yml config
docker compose --env-file .env.vps -f compose.vps.yml up -d
docker compose --env-file .env.vps -f compose.vps.yml logs -f web caddy
```

The one-shot `migrate` service runs `deploy/migrate.sh` (migrations +
`collectstatic`) before `web`, `worker` and `caddy` start.

Create the first administrator:

```bash
docker compose --env-file .env.vps -f compose.vps.yml exec web \
  python manage.py createsuperuser
```

Verify `https://your-domain/health/`, `https://your-domain/ready/` and the homepage.

## Updates

Normal releases are deployed by the CD workflow (see [CI_CD.md](CI_CD.md)). To
deploy or roll back a specific tag by hand:

```bash
git pull --ff-only   # keeps compose.vps.yml / deploy/ scripts current
export IMAGE_TAG=sha-<tag>
docker compose --env-file .env.vps -f compose.vps.yml pull migrate web worker beat
docker compose --env-file .env.vps -f compose.vps.yml run --rm --no-deps migrate
docker compose --env-file .env.vps -f compose.vps.yml up -d --no-deps --force-recreate web worker beat
docker image prune -f
```

## Backups

Run `sh ./deploy/backup.sh` daily from cron and copy backups to storage outside
the VPS. Backups go to `/var/backups/ujuzi-space` by default (`BACKUP_DIR`) and
are restored with `deploy/restore.sh` (`--list`, `--latest`, `--date`, `--dry-run`). Provider snapshots alone are not a database backup.

Example daily cron entry:

```cron
15 2 * * * cd /opt/ujuzi-space && sh ./deploy/backup.sh >> /var/log/ujuzi-space-backup.log 2>&1
```
