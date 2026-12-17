# Soteria Forge on one server (VPS)

Production beta runs on a single Ubuntu server (4 vCPU, 8 GB, 200 GB NVMe) with
Coolify for the dashboard and its Traefik proxy for routing and TLS. The whole
codebase lives on the server in `/opt/soteriaforge` and every image is built there:
no GitHub Actions, no registry.

| Piece                       | Where                                                                                                                                                      |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Media files                 | `files` service (S3-compatible gateway, versitygw) at `https://files.<root>`, data in `/srv/forge-files` on this disk                                      |
| Postgres 17 + pgvector      | `db` service, volume `forge_pgdata` (not exposed to the internet)                                                                                          |
| API                         | `api` service, `https://api.<root>`; migrates and refreshes `forge_app` on start                                                                           |
| SCORM content origin        | `content` service, `https://$CONTENT_HOST`                                                                                                                 |
| Unity sims (WebGPU/WebGL 2) | `games` service (nginx), `https://games.<root>`, builds in `/srv/forge-games`; publish with `publish-game.sh` ([how-to](../../docs/unity-web-delivery.md)) |
| Background jobs             | `jobs` service runs `jobs.sh`: SCORM, media, CRM every 5 minutes; training matrix + retention daily 09:00 UTC                                              |
| Learner                     | `https://<tenant>.<root>`                                                                                                                                  |
| Admin                       | `https://<tenant>.admin.<root>`                                                                                                                            |
| Superadmin                  | `https://app.<root>`                                                                                                                                       |
| Storefront                  | `https://<root>` and `www`                                                                                                                                 |

## Deploy or update

```sh
ssh root@<server>
cd /opt/soteriaforge && deploy/vps/deploy.sh            # latest main (VPS branch until PR 63 merges)
deploy/vps/deploy.sh origin/some-branch                  # or any ref
```

The first run writes `deploy/vps/.env` (mode 600) with fresh database and Django
secrets. A full build takes roughly 15 to 30 minutes; the backend image is built first,
then the four Angular apps share one build stage that compiles them one at a time
(`frontend.Dockerfile`), so the box never runs four Angular builds at once. 8 GB of
swap covers peaks. The running site keeps serving until `docker compose up -d` swaps in
the new containers.

## Secrets

Set a value without it appearing on screen, in chat or in shell history:

```sh
deploy/vps/set-secret.sh EMAIL_HOST_PASSWORD
deploy/vps/deploy.sh
```

## TLS

Every host gets its own Let's Encrypt certificate through the HTTP challenge as soon
as its DNS points at the server. The domain's DNS is at Bluehost, which has no API for
the DNS challenge, so there are no wildcard certificates. Routing still uses wildcard
rules, and `tenant-certs.sh` (cron, every 5 minutes) writes one router per tenant into
the Coolify proxy's dynamic config so each `<tenant>.<root>` and
`<tenant>.admin.<root>` gets a certificate within minutes of the tenant being created.
It also redirects http to https. DNS needs wildcard A records for `*.<root>` and
`*.admin.<root>`.

## Backups

Nightly at 07:30 UTC `backup.sh` (cron file `/etc/cron.d/forge-backup`):

| What                          | On this server (`/var/backups/forge`) | Off this server (encrypted, Backblaze B2)                         |
| ----------------------------- | ------------------------------------- | ----------------------------------------------------------------- |
| Database dump (`pg_dump -Fc`) | 7 days                                | every night for 35 days, plus the 1st of each month for 13 months |
| `.env` + Coolify proxy routes | 7 days                                | 35 days                                                           |
| Media (`/srv/forge-files`)    | one rolling copy                      | mirror; changed or deleted files kept 30 days                     |

Everything is encrypted on this server before it leaves (rclone `crypt`: contents and
file names), so Backblaze only ever holds unreadable data. B2 deletes only _hide_
files and the bucket lifecycle rule removes them 30 days later, so nothing on this box
can wipe the history at once. Every Sunday at 09:15 UTC `restore-test.sh` downloads the
newest dump, restores it into a throwaway Postgres container (never the live one) and
checks it. Both jobs ping a heartbeat (see Monitoring), so a missed night, a failed
copy, a failed restore test or a disk over 85% full sends an alert. Log:
`/var/log/forge-backup.log`.

### Set up off-server backups (once, about 15 minutes)

1. **Backblaze account.** Sign up at backblaze.com, choose **B2 Cloud Storage**. The
   first 10 GB are free, then about $7 per TB per month.
2. **Bucket.** B2 Cloud Storage > Buckets > Create a Bucket. Name: something unique
   such as `soteriaforge-backups-<random>`. Files in bucket: **Private**. Default
   encryption: **Enable** (extra layer; ours is already encrypted). Object Lock: off.
3. **Lifecycle.** On the bucket, Lifecycle Settings > **Keep only the last version of
   the file** (this removes hidden files after 1 day by default; choose _Use custom
   lifecycle rules_ and set _days till hide → delete_ to **30** to keep a month).
4. **Key.** Application Keys > Add a New Application Key. Name `forge-vps`. Allow
   access to: **only this bucket**. Type of access: **Read and Write**. Leave the rest.
   Copy the **keyID** and **applicationKey** (shown once).
5. **On the server:**

   ```sh
   cd /opt/soteriaforge
   deploy/vps/set-secret.sh BACKUP_B2_KEY_ID      # paste keyID
   deploy/vps/set-secret.sh BACKUP_B2_APP_KEY     # paste applicationKey
   deploy/vps/backup-setup.sh <bucket-name>
   deploy/vps/backup.sh                            # first run, watch it finish
   ```

   `backup-setup.sh` installs rclone, makes the encryption password and salt, checks it
   can write and read back an encrypted file, installs the cron jobs and prints the two
   encryption values **once**. Put them, with the B2 keyID, applicationKey and bucket
   name, in a password manager item called "Forge backup keys". Without them the
   off-server copy cannot be opened if this server is lost.

### Restore

One bad table or a mistake, on the same server (newest local dump):

```sh
cd /opt/soteriaforge/deploy/vps
ls -t /var/backups/forge/forge-*.dump | head
docker compose exec -T db pg_restore -U forge -d forge --clean --if-exists < /var/backups/forge/<file>.dump
```

### Restore after losing the server

1. New Ubuntu server, harden it and install Docker + Coolify as before, clone the repo
   to `/opt/soteriaforge`.
2. Create `deploy/vps/.env` holding only the five values from the password manager
   (`BACKUP_B2_KEY_ID`, `BACKUP_B2_APP_KEY`, `BACKUP_B2_BUCKET`,
   `BACKUP_CRYPT_PASSWORD`, `BACKUP_CRYPT_SALT`), then run `deploy/vps/offsite-fetch.sh`.
   It downloads the newest dump, settings and media to `/var/restore/forge`.
3. `tar -xzf /var/restore/forge/config-*.tar.gz -C /` puts back the old `.env` (same
   secrets and encryption keys) and proxy routes. Copy media back:
   `rsync -a /var/restore/forge/files/ /srv/forge-files/`.
4. Start only the database, restore, then deploy:

   ```sh
   cd /opt/soteriaforge/deploy/vps && docker compose up -d db
   docker compose exec -T db pg_restore -U forge -d forge --clean --if-exists < /var/restore/forge/forge-*.dump
   cd ../.. && deploy/vps/deploy.sh
   ```

5. Point the Bluehost DNS records at the new server's IP and re-run
   `backup-setup.sh <bucket>` to put the cron jobs back.

## Monitoring and alerts

Two free services, each watching from outside this server so they still alert when
it is off:

| Service             | Watches                                                                                                             | Free tier (Dec 2026)                               |
| ------------------- | ------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| Better Stack Uptime | the sites answering (every 3 minutes) and certificates; heartbeats from backups, the restore test and the jobs loop | 10 monitors, 10 heartbeats, commercial use allowed |
| Sentry              | errors in the API, jobs and all four web apps, with stack traces                                                    | Developer plan: 1 user, 5,000 errors a month       |

### Better Stack (uptime + heartbeats)

Sign up at betterstack.com (Uptime). Install the **Better Stack** phone app and sign
in so alerts arrive as push notifications as well as email. Create these monitors
(Monitors > Create monitor, check every 3 minutes, alert by email + push):

| Monitor        | URL                                   | Alert when                         |
| -------------- | ------------------------------------- | ---------------------------------- |
| Website        | `https://www.<root>`                  | URL becomes unavailable            |
| API + database | `https://api.<root>/healthz`          | URL doesn't contain keyword `true` |
| Platform admin | `https://app.<root>`                  | URL becomes unavailable            |
| Learner app    | `https://<first tenant>.<root>`       | URL becomes unavailable            |
| Admin app      | `https://<first tenant>.admin.<root>` | URL becomes unavailable            |
| Course content | `https://content.<root>/healthz`      | URL doesn't contain keyword `true` |
| Media files    | `files.<root>` port 443               | TCP port unreachable               |

Turn on **SSL certificate expiration** (14 days) and **Domain expiration** alerts on the
Website monitor. Then Heartbeats > Create heartbeat, three times:

| Heartbeat       | Expect a ping every | Grace   | Put its URL in `.env` as |
| --------------- | ------------------- | ------- | ------------------------ |
| Nightly backup  | 1 day               | 3 hours | `BACKUP_HEARTBEAT_URL`   |
| Restore test    | 7 days              | 6 hours | `RESTORE_HEARTBEAT_URL`  |
| Background jobs | 5 minutes           | 10 min  | `JOBS_HEARTBEAT_URL`     |

```sh
deploy/vps/set-secret.sh BACKUP_HEARTBEAT_URL
deploy/vps/set-secret.sh RESTORE_HEARTBEAT_URL
deploy/vps/set-secret.sh JOBS_HEARTBEAT_URL
docker compose -f deploy/vps/compose.yaml up -d jobs   # jobs picks up its URL
```

The backup scripts call `<url>/fail` on any error, which alerts at once instead of
waiting for the grace period. Text messages and phone calls need a paid Better Stack
plan; the push notification from the app does the same job for the beta.

### Sentry (errors)

Sign up at sentry.io (Developer plan, free). Create two projects:

1. **Platform: Django**, name `forge-api`. Copy its DSN, then
   `deploy/vps/set-secret.sh SENTRY_DSN`. Covers the API, content origin and jobs.
2. **Platform: Browser JavaScript**, name `forge-web`. Copy its DSN, then
   `deploy/vps/set-secret.sh FORGE_SENTRY_DSN`. Covers learner, admin, superadmin and
   storefront (each event is tagged with its app). This DSN is built into the public
   web bundles, which is how Sentry is designed to work: it can only send errors.

Run `deploy/vps/deploy.sh` so the web apps are rebuilt with the DSN. In each project,
Alerts > the default _"Alert me on high priority issues"_ rule emails you; add the
Sentry phone app for push. No learner names, emails or tokens are sent
(`backend/forge/sentry.py` scrubs requests; the browser sink sends no user data).

## Server hardening (done once)

Key-only SSH (`PermitRootLogin prohibit-password`, passwords off), ufw allowing 22,
80 and 443, fail2ban, unattended security upgrades, 8 GB swapfile with
`vm.swappiness=10`. Docker publishes ports past ufw, so Coolify's own ports
(8000, 6001, 6002, 8080) are filtered in the `DOCKER-USER` chain once the dashboard
has its own domain.

## Speed settings

`compose.yaml` carries the settings that make the 4 vCPU / 8 GB box faster:

- **Postgres** starts with `shared_buffers=1GB`, `effective_cache_size=3GB`, `work_mem=8MB`
  and SSD-friendly cost settings. Postgres's own defaults assume about 1 GB of RAM.
  Check after a deploy: `docker compose exec db psql -U forge -c 'show shared_buffers'`
  should print `1GB`.
- **Compression**: the learner, admin and superadmin containers compress text files
  (nginx, `docker/nginx.conf`); the API and the public site are compressed by Traefik
  (`forge-compress` middleware, event streams excluded). Check:
  `curl -sI -H 'Accept-Encoding: gzip' https://app.<root>/ | grep -i content-encoding`.
- **Browser caching**: files whose names carry a build hash are cached for a year;
  everything under `/assets/`, `/icons/` and `favicon.ico` for an hour, because those keep
  their names between releases.
- **Container logs** are capped at 3 files of 10 MB per service.
- **Web server**: `uvicorn[standard]` (uvloop and httptools) runs the API with `--ws none`,
  since the API has no WebSocket routes.

Changing the Postgres line restarts the database container on the next `deploy.sh`
(a few seconds of downtime).
