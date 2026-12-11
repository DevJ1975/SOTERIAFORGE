# All four Angular apps for the single-server (VPS) deploy, built ONCE in one stage
# and one app at a time, so a 4 vCPU / 8 GB box does not run four Angular builds at
# the same time. Build context is the repo root. Same runtimes as the root Dockerfile.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build

WORKDIR /workspace
COPY package.json package-lock.json .npmrc ./
RUN npm ci --legacy-peer-deps
COPY . .

# Public build-time settings only: they ship in the bundles.
ARG FORGE_ROOT_DOMAIN
ARG FORGE_API_BASE_URL
ARG FORGE_CONTACT_EMAIL=
ARG FORGE_SENTRY_DSN=
ARG FORGE_ENVIRONMENT=production
ENV NODE_OPTIONS=--max-old-space-size=3072 \
    NX_DAEMON=false
RUN set -e; \
    export FORGE_API_BASE_URL FORGE_CONTACT_EMAIL FORGE_SENTRY_DSN FORGE_ENVIRONMENT; \
    FORGE_ROOT_DOMAIN="${FORGE_ROOT_DOMAIN}" node scripts/forge-env.mjs learner; \
    FORGE_ROOT_DOMAIN="admin.${FORGE_ROOT_DOMAIN}" node scripts/forge-env.mjs admin; \
    FORGE_ROOT_DOMAIN="${FORGE_ROOT_DOMAIN}" node scripts/forge-env.mjs superadmin; \
    FORGE_ROOT_DOMAIN="${FORGE_ROOT_DOMAIN}" node scripts/forge-env.mjs storefront; \
    npx nx run-many -t build -p learner,admin,superadmin,storefront \
      --configuration=production --parallel=1 --skip-nx-cache

FROM nginxinc/nginx-unprivileged:alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e AS static-base
USER root
RUN apk upgrade --no-cache
USER nginx
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/ || exit 1

FROM static-base AS learner
COPY --from=build /workspace/dist/apps/learner/browser/ /usr/share/nginx/html/

FROM static-base AS admin
COPY --from=build /workspace/dist/apps/admin/browser/ /usr/share/nginx/html/

FROM static-base AS superadmin
COPY --from=build /workspace/dist/apps/superadmin/browser/ /usr/share/nginx/html/

FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS storefront
ENV NODE_ENV=production \
    PORT=4000
RUN apk upgrade --no-cache
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci --omit=dev --workspaces=false --legacy-peer-deps \
 && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
      /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack
COPY --from=build --chown=node:node /workspace/dist/apps/storefront/browser/ ./browser/
COPY --from=build --chown=node:node /workspace/dist/apps/storefront/server/ ./server/
USER node
EXPOSE 4000
CMD ["node", "server/server.mjs"]
