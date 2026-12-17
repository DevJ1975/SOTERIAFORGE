# Soteria Forge API and isolated content service. Build context is backend/ (Railway, or ECR for AWS).
# Base images are pinned by digest; Dependabot (.github/dependabot.yml) bumps them.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS scorm-runtime
WORKDIR /runtime
COPY runtime/package.json runtime/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

# Pick up Debian security fixes released since the pinned digest. ffmpeg is for the
# video worker (manage.py process_media, rust/forge-media); it encodes on the CPU.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
# The base image's pip is unused (uv installs everything) and carries its own vendored
# packages with known CVEs; remove it from the runtime image.
RUN rm -rf /usr/local/lib/python3.13/site-packages/pip /usr/local/lib/python3.13/site-packages/pip-* /usr/local/bin/pip*

COPY . .
# The Rust modules (simulator scoring, course builder rules, offline sync, media, package import), pinned by SHA-256 in
# rust-wheels.lock. Skipped when there is no lock; those features then answer 503.
RUN python install_rust_wheels.py rust-wheels.lock \
 && python -c "import importlib.util as u; print('forge_sim', bool(u.find_spec('forge_sim')), 'forge_deck', bool(u.find_spec('forge_deck')), 'forge_media', bool(u.find_spec('forge_media')), 'forge_package', bool(u.find_spec('forge_package')), 'forge_sync', bool(u.find_spec('forge_sync')))"
COPY --from=scorm-runtime /runtime/node_modules/scorm-again/dist/scorm-again.min.js /app/runtime/node_modules/scorm-again/dist/scorm-again.min.js
RUN DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput

RUN useradd --create-home --uid 10001 forge && chown -R forge /app
USER forge

# Railway and the AWS load balancer probe /healthz themselves; this covers plain
# docker / compose. /healthz is answered before the host check and pings the database.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8000'), timeout=4)" || exit 1

# PORT comes from the platform (Railway injects it; set it in an AWS task definition).
# Proxy headers let Django see the original https scheme behind the load balancer.
# WEB_KEEP_ALIVE must exceed an AWS load balancer's idle timeout (60s) to avoid 502s.
CMD ["sh", "-c", "exec uvicorn forge.asgi:application --host 0.0.0.0 --port ${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --ws none --timeout-keep-alive ${WEB_KEEP_ALIVE:-5} --proxy-headers --forwarded-allow-ips='*' --log-config forge/uvicorn_logging.json"]
