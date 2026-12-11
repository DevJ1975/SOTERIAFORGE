#!/usr/bin/env bash
# Gives every tenant host its own Let's Encrypt certificate through the HTTP challenge.
# soteriaforge.online's DNS is at Bluehost, which has no API Traefik can use, so
# wildcard (DNS-01) certificates are not possible. Instead this writes one Traefik
# router per tenant (<tenant>.<root> and <tenant>.admin.<root>) into the Coolify proxy's
# dynamic config; Traefik requests each certificate on its own. Also redirects
# http to https for every Forge host. Run from root's crontab every 5 minutes:
#   */5 * * * * /opt/soteriaforge/deploy/vps/tenant-certs.sh >/dev/null 2>&1
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(grep -E '^ROOT_DOMAIN=' .env | cut -d= -f2-)"
OUT=/data/coolify/proxy/dynamic/forge-tenants.yaml
TMP="$(mktemp)"

slugs="$(docker compose exec -T db psql -U forge -d forge -tAc \
  "select id from tenants_tenant where status in ('active','provisioning') order by id" \
  | grep -E '^[a-z0-9-]+$' || true)"

{
  echo "# Written by deploy/vps/tenant-certs.sh. Do not edit by hand."
  echo "http:"
  echo "  middlewares:"
  echo "    forge-https:"
  echo "      redirectScheme: {scheme: https, permanent: true}"
  echo "  routers:"
  echo "    forge-http-redirect:"
  echo "      entryPoints: [http]"
  echo "      rule: \"Host(\`${ROOT}\`) || HostRegexp(\`^.+\\\\.${ROOT//./\\\\.}\$\`)\""
  echo "      priority: 1"
  echo "      middlewares: [forge-https]"
  echo "      service: noop@internal"
  for slug in $slugs; do
    for kind in learner admin; do
      if [ "$kind" = admin ]; then host="${slug}.admin.${ROOT}"; else host="${slug}.${ROOT}"; fi
      echo "    forge-t-${kind}-${slug}:"
      echo "      entryPoints: [https]"
      echo "      rule: \"Host(\`${host}\`)\""
      echo "      priority: 90"
      echo "      service: forge-${kind}@docker"
      echo "      tls: {certResolver: letsencrypt}"
    done
  done
} > "$TMP"

if ! cmp -s "$TMP" "$OUT" 2>/dev/null; then
  install -m 644 "$TMP" "$OUT"
  echo "[tenant-certs] updated: $(echo $slugs | wc -w) tenants"
fi
rm -f "$TMP"
