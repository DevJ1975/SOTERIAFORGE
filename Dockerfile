# Frontend images. Railway builds the last stage, static-runtime (learner, admin,
# superadmin; set APP). docker compose picks stages by target. The storefront's
# Railway image is docker/storefront.Dockerfile, because Railway cannot pick a stage.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build

WORKDIR /workspace

COPY package.json package-lock.json .npmrc ./
COPY . .

RUN npm ci --legacy-peer-deps

ARG APP=learner
ARG CONFIGURATION=production
# Public build-time settings (Railway passes matching service variables). Without
# them the committed environment.ts is used. Never pass a secret: it ships in the bundle.
ARG FORGE_API_BASE_URL=
ARG FORGE_ROOT_DOMAIN=
ARG FORGE_CONTACT_EMAIL=
ARG FORGE_SENTRY_DSN=
ARG FORGE_ENVIRONMENT=
RUN FORGE_API_BASE_URL="${FORGE_API_BASE_URL}" FORGE_ROOT_DOMAIN="${FORGE_ROOT_DOMAIN}" \
    FORGE_CONTACT_EMAIL="${FORGE_CONTACT_EMAIL}" FORGE_SENTRY_DSN="${FORGE_SENTRY_DSN}" \
    FORGE_ENVIRONMENT="${FORGE_ENVIRONMENT}" node scripts/forge-env.mjs "${APP}" \
 && npx nx build "${APP}" --configuration="${CONFIGURATION}"

FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS storefront-runtime

ENV NODE_ENV=production \
    PORT=4000

# Base images are pinned by digest (Dependabot bumps them); this picks up OS security
# fixes released since that digest.
RUN apk upgrade --no-cache

WORKDIR /app

COPY package.json package-lock.json .npmrc ./
# The runtime needs only `node`; the bundled npm/corepack carry their own vulnerable
# dependencies, so drop them from the shipped image.
RUN npm ci --omit=dev --workspaces=false --legacy-peer-deps \
 && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
      /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack

COPY --from=build --chown=node:node /workspace/dist/apps/storefront/browser/ ./browser/
COPY --from=build --chown=node:node /workspace/dist/apps/storefront/server/ ./server/

USER node
EXPOSE 4000
CMD ["node", "server/server.mjs"]

# Unprivileged nginx: runs as uid 101 and listens on 8080 (no root, no port 80).
FROM nginxinc/nginx-unprivileged:alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e AS static-runtime

USER root
# Base images are pinned by digest (Dependabot bumps them); this picks up OS security
# fixes released since that digest.
RUN apk upgrade --no-cache

USER nginx

ARG APP=learner
COPY --from=build /workspace/dist/apps/${APP}/browser/ /usr/share/nginx/html/
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/ || exit 1
