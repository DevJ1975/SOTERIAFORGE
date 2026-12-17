#!/usr/bin/env bash
# Put a Unity web build on the games host, https://games.<root>/<product>/<version>/.
# Run on the server as root:
#
#   cd /opt/soteriaforge && deploy/vps/publish-game.sh <product> <version> <build>
#
#   <product>  short lower-case name, e.g. forklift, forge-games, fire-trainer
#   <version>  the build's version, e.g. 1.6.0 (from the product's VERSION file)
#   <build>    the Unity build folder (the one holding index.html and Build/), or a
#              .tar.gz / .tgz / .zip of it, or an https:// link to such an archive
#
# Example (forklift sim copied up from the Mac with scp):
#   deploy/vps/publish-game.sh forklift 1.6.0 /root/uploads/WebGL-Forge.tgz
#
# What it checks before anything goes live, and why:
#  - index.html and Build/*.loader.js are there (otherwise it is not a Unity web build).
#  - No gzip-compressed .unityweb files. The games host tells browsers every .unityweb
#    file is Brotli (the file name does not say), so a gzip build would fail to load.
#    Build with Brotli, which is what every Forge project uses.
#  - The version folder does not exist yet. Files under a version are cached by
#    browsers for a year, so a changed build must get a new version number. FORCE=1
#    overrides this for an emergency, but learners who already opened the old copy
#    may keep it until their browser cache is cleared.
#
# The new folder is unpacked next to the live ones and moved into place in one step,
# so a learner never loads half a build. Full how-to: docs/unity-web-delivery.md.
set -euo pipefail

ROOT=/srv/forge-games
ENV_FILE="$(cd "$(dirname "$0")" && pwd)/.env"

usage() { sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
die() { echo "[publish-game] $*" >&2; exit 1; }

[ $# -eq 3 ] || usage
PRODUCT="$1" VERSION="$2" SOURCE="$3"

# Names end up in URLs and folder paths: keep them boring.
[[ "$PRODUCT" =~ ^[a-z0-9][a-z0-9-]{0,40}$ ]] || die "product must be lower-case letters, digits and dashes: '$PRODUCT'"
[[ "$VERSION" =~ ^[0-9][0-9A-Za-z.+-]{0,40}$ ]] || die "version must start with a digit, e.g. 1.6.0: '$VERSION'"

ROOT_DOMAIN=$(grep -E '^ROOT_DOMAIN=' "$ENV_FILE" 2>/dev/null | cut -d= -f2- || true)
[ -n "$ROOT_DOMAIN" ] || die "ROOT_DOMAIN not found in $ENV_FILE (run this from the Forge checkout on the server)"
HOST="games.$ROOT_DOMAIN"

TARGET="$ROOT/$PRODUCT/$VERSION"
if [ -e "$TARGET" ] && [ "${FORCE:-}" != "1" ]; then
  die "$TARGET already exists. Give the build a new version number (browsers cache a version for a year), or run with FORCE=1 to replace it anyway."
fi

mkdir -p "$ROOT/$PRODUCT"
# Unpack on the same disk as the live folders so the final move is instant.
WORK=$(mktemp -d "$ROOT/.incoming-XXXXXX")
trap 'rm -rf "$WORK"' EXIT

echo "==> Unpacking $SOURCE"
case "$SOURCE" in
  https://*)
    curl -fSL --progress-bar "$SOURCE" -o "$WORK/download"
    SOURCE="$WORK/download"
    ;;
  http://*) die "use an https:// link" ;;
esac
mkdir -p "$WORK/site"
if [ -d "$SOURCE" ]; then
  cp -a "$SOURCE/." "$WORK/site/"
elif unzip -tq "$SOURCE" >/dev/null 2>&1; then
  unzip -q "$SOURCE" -d "$WORK/site"
elif tar -tzf "$SOURCE" >/dev/null 2>&1; then
  tar -xzf "$SOURCE" -C "$WORK/site" --no-same-owner
else
  die "$SOURCE is not a folder, .zip or .tar.gz"
fi

# Archives often wrap the build in one folder (WebGL-Forge/index.html): step into it.
SITE="$WORK/site"
while [ ! -f "$SITE/index.html" ]; do
  mapfile -t entries < <(find "$SITE" -mindepth 1 -maxdepth 1 ! -name '.*' ! -name '__MACOSX')
  [ ${#entries[@]} -eq 1 ] && [ -d "${entries[0]}" ] || die "no index.html at the top of the build"
  SITE="${entries[0]}"
done

echo "==> Checking the build"
compgen -G "$SITE/Build/*.loader.js" >/dev/null || die "no Build/*.loader.js: is this a Unity web build?"
bad=0
while IFS= read -r -d '' f; do
  # gzip files start with the bytes 1f 8b. Brotli has no signature, so this is the check we can make.
  if [ "$(head -c 2 "$f" | od -An -tx1 | tr -d ' \n')" = "1f8b" ]; then
    echo "   gzip, not Brotli: ${f#"$SITE"/}" >&2
    bad=1
  fi
done < <(find "$SITE/Build" -type f \( -name '*.unityweb' -o -name '*.br' \) -print0)
[ "$bad" -eq 0 ] || die "rebuild with Compression Format = Brotli (Player Settings > Publishing Settings)"

du -sh "$SITE" | awk '{print "   size: " $1}'
ls "$SITE/Build" | sed 's/^/   Build\//'

# nginx reads as its own user, and Unity writes some build files as 600.
chmod -R u=rwX,go=rX "$SITE"
chown -R root:root "$SITE"

echo "==> Going live at $TARGET"
if [ -e "$TARGET" ]; then
  mv "$TARGET" "$WORK/replaced"
  echo "   (replaced the existing $VERSION because FORCE=1)"
fi
mv "$SITE" "$TARGET"

URL="https://$HOST/$PRODUCT/$VERSION/index.html"
echo "==> Checking $URL through the proxy"
loader=$(cd "$TARGET/Build" && ls *.loader.js | head -1)
wasm=$(cd "$TARGET/Build" && ls *.wasm.* 2>/dev/null | head -1 || true)
code=$(curl -sk --noproxy '*' -o /dev/null -w '%{http_code}' --resolve "$HOST:443:127.0.0.1" "$URL" || true)
echo "   index.html: HTTP $code"
curl -sk --noproxy '*' -o /dev/null -w '   loader.js:  HTTP %{http_code}\n' --resolve "$HOST:443:127.0.0.1" "https://$HOST/$PRODUCT/$VERSION/Build/$loader" || true
if [ -n "$wasm" ]; then
  curl -sk --noproxy '*' -D - -o /dev/null --resolve "$HOST:443:127.0.0.1" -H 'Accept-Encoding: br, gzip' \
    "https://$HOST/$PRODUCT/$VERSION/Build/$wasm" | grep -iE '^(HTTP|content-type|content-encoding|cache-control)' | sed 's/^/   wasm: /' || true
fi
if [ "$code" != "200" ]; then
  echo "!! The page did not answer 200. Is the games container up (docker compose ps games)?" >&2
  echo "   The first visit to a new host name can take a minute while its certificate is issued." >&2
fi

echo
echo "Done. Point the lesson at:"
echo "   $URL"
echo "e.g. seed_forklift_demo --au-url $URL   or   seed_forge_manufacturing --games-url $URL"
