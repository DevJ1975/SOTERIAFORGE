# Storefront image for Railway (Node SSR). Same build as the root Dockerfile, with the
# storefront runtime as the last stage. Keep the two build stages in step.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build

WORKDIR /workspace

COPY package.json package-lock.json .npmrc ./
COPY . .

RUN npm ci --legacy-peer-deps

ARG APP=storefront
ARG CONFIGURATION=production
# Public build-time settings (Railway passes matching service variables). Without
# them the committed environment.ts is used. Never pass a secret: it ships in the bundle.
ARG FORGE_API_BASE_URL=
ARG FORGE_ROOT_DOMAIN=
ARG FORGE_CONTACT_EMAIL=
RUN FORGE_API_BASE_URL="${FORGE_API_BASE_URL}" FORGE_ROOT_DOMAIN="${FORGE_ROOT_DOMAIN}" \
    FORGE_CONTACT_EMAIL="${FORGE_CONTACT_EMAIL}" node scripts/forge-env.mjs "${APP}" \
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
