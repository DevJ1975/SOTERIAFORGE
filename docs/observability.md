# Observability

## Backend (Django API)

- **Logging**: plain-text lines from the standard `logging` module to stdout,
  collected by Railway logs (`LOGGING` in `backend/forge/settings.py`). Log calls
  carry IDs and error types, not emails, passwords or tokens. Not yet done: JSON
  format, a request ID per line, and redaction of the one-time cmi5 fetch secret
  and launch token that uvicorn's access log records in URL paths.
- **Who did what** is recorded in the audit log (below), not in operational logs.
- **Error reporting**: uncaught errors go to Sentry when `SENTRY_DSN` is set; DRF
  returns typed error bodies (`{"detail": ...}`) to clients.
- **Audit trail**: privileged actions also append to the immutable audit log
  (see `docs/compliance.md`) — distinct from operational logs.

## Frontend (Angular apps)

- `@assurance/ui` provides `provideObservability(sink?)`: a custom Angular
  `ErrorHandler` that forwards uncaught errors + telemetry events to a pluggable
  `TelemetrySink` (default: console). The learner, admin, superadmin and storefront apps use
  `SentryTelemetrySink` (libs/ui, no SDK dependency) when the build sets
  `FORGE_SENTRY_DSN` (a Railway service variable on each frontend; the DSN is public
  by design). Events carry the error, page path, app tag and `FORGE_ENVIRONMENT`;
  no user, email, cookie or query string. At most 20 distinct errors per page load.
- **Web Vitals**: SSR + incremental hydration (storefront) and route-level
  `@defer` for heavy widgets (players/games) keep LCP/TBT low; build budgets fail
  CI on regressions.

## Dashboards & alerting (deployment-time)

- Railway metrics and Sentry dashboards: API latency/error rate, Postgres
  connections and slow queries.
- Alerts: API error-rate and latency thresholds, failed deploys, repeated
  authentication lockouts, budget overruns.

## What ships vs. what's wired at deploy

| Concern                                | In repo    | Deployment-time             |
| -------------------------------------- | ---------- | --------------------------- |
| API logging (plain text; JSON planned) | partial    | log-based metrics/alerts    |
| Client `ErrorHandler` + sink interface | ✅         | Sentry sink + DSN           |
| Perf budgets in CI                     | ✅         | —                           |
| Dashboards & alerts                    | documented | created in Railway / Sentry |
