#!/usr/bin/env bash
# Set one value in deploy/vps/.env without it showing on screen or in shell history.
#   deploy/vps/set-secret.sh EMAIL_HOST_PASSWORD
set -euo pipefail
KEY="${1:?usage: set-secret.sh KEY}"
ENV_FILE="$(dirname "$0")/.env"
read -r -s -p "Paste the value for $KEY, then press Enter: " VALUE; echo
[ -n "$VALUE" ] || { echo "Nothing entered, not changed."; exit 1; }
python3 - "$ENV_FILE" "$KEY" "$VALUE" <<'PY'
import sys, re
path, key, value = sys.argv[1:]
lines = open(path).read().splitlines()
out, done = [], False
for line in lines:
    if re.match(rf"^{re.escape(key)}=", line):
        out.append(f"{key}={value}"); done = True
    else:
        out.append(line)
if not done:
    out.append(f"{key}={value}")
open(path, "w").write("\n".join(out) + "\n")
PY
echo "Saved $KEY. Run deploy/vps/deploy.sh (or ask Claude) to apply it."
