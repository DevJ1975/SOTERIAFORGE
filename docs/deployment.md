# Deployment runbook

Production runs on one VPS: Docker Compose behind Coolify's Traefik, built on the
server from `main`. Setup, deploys, backups, monitoring and speed settings are all in
[`deploy/vps/README.md`](../deploy/vps/README.md). To deploy, in the Coolify terminal:

```sh
cd /opt/soteriaforge && bash deploy/vps/deploy.sh
```

Never run it if `deploy/vps/.env` is missing: a new database password would not match
the existing database.

Other guides:

- **Video classrooms:** [LiveKit deployment runbook](../deploy/livekit/README.md) and
  [classroom guide](./video-classrooms.md).
- **Local Django + Ollama course tutor:** [local AI tutor guide](./local-ai-tutor.md).
  It needs the API and inference on the same host and is off by default.
- **SCORM imports and external xAPI reporting:** [SCORM and xAPI guide](./scorm-cmi5.md).
  Playback uses a separate content-only origin; never serve packages from the API or
  app origin.
- **Email:** [email.md](email.md).
- **Open Badges 3.0 issuer key:** [open-badges.md](open-badges.md).
- **Provisioning a tenant:** [tenant-provisioning-runbook.md](tenant-provisioning-runbook.md).

## Frontend environment

`FORGE_API_BASE_URL` (the API's public URL) is a build argument for each frontend.
`scripts/forge-env.mjs` writes it into `apps/<app>/src/environments/environment.ts` at
build time. `FORGE_ROOT_DOMAIN` sets the root domain. The frontends and the API share
one site (`*.<root>`), so the refresh cookie stays `SameSite=Lax`.

## CI

`.github/workflows/ci.yml` runs `format`, `lint`, `test`, a per-project `build`
matrix, `e2e`, `backend` (ruff, migrations check, pytest on Postgres/pgvector, OpenAPI
schema) and `docker` (builds every image and runs `manage.py check --deploy`). CI does
not deploy; the server builds and deploys itself with `deploy.sh`.

The setup before the VPS (Railway, then an AWS plan) is described in
[archive/railway-go-live-plan.md](./archive/railway-go-live-plan.md).
