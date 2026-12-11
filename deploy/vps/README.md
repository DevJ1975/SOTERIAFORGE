# Soteria Forge on one server (VPS)

Production beta runs on a single Ubuntu server (4 vCPU, 8 GB, 200 GB NVMe) with
Coolify for the dashboard and its Traefik proxy for routing and TLS. The whole
codebase lives on the server in `/opt/soteriaforge` and every image is built there:
no GitHub Actions, no registry.

| Piece                  | Where                                                                                                                 |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Media files            | `files` service (S3-compatible gateway, versitygw) at `https://files.<root>`, data in `/srv/forge-files` on this disk |
| Postgres 17 + pgvector | `db` service, volume `forge_pgdata` (not exposed to the internet)                                                     |
| API                    | `api` service, `https://api.<root>`; migrates and refreshes `forge_app` on start                                      |
| SCORM content origin   | `content` service, `https://$CONTENT_HOST`                                                                            |
| Background jobs        | `jobs` service runs `jobs.sh`: SCORM, media, CRM every 5 minutes; training matrix + retention daily 09:00 UTC         |
| Learner                | `https://<tenant>.<root>`                                                                                             |
| Admin                  | `https://<tenant>.admin.<root>`                                                                                       |
| Superadmin             | `https://app.<root>`                                                                                                  |
| Storefront             | `https://<root>` and `www`                                                                                            |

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

`backup.sh` dumps the database nightly to `/var/backups/forge` (7 days) and copies it
off the box with rclone when `BACKUP_REMOTE` is set. Restore:

```sh
docker compose -f deploy/vps/compose.yaml exec -T db pg_restore -U forge -d forge --clean --if-exists < file.dump
```

## Server hardening (done once)

Key-only SSH (`PermitRootLogin prohibit-password`, passwords off), ufw allowing 22,
80 and 443, fail2ban, unattended security upgrades, 8 GB swapfile with
`vm.swappiness=10`. Docker publishes ports past ufw, so Coolify's own ports
(8000, 6001, 6002, 8080) are filtered in the `DOCKER-USER` chain once the dashboard
has its own domain.
