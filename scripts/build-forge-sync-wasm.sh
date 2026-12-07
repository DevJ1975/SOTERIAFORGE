#!/usr/bin/env bash
# Build the offline sync rules (rust/forge-sync-wasm) for the learner app.
#
# Needs the wasm32-unknown-unknown target and wasm-bindgen-cli at the same version as the
# wasm-bindgen crate in rust/Cargo.lock:
#   rustup target add wasm32-unknown-unknown
#   cargo install wasm-bindgen-cli --version <version from rust/Cargo.lock> --locked
#
# Writes the JS glue to apps/learner/src/app/sync/wasm/ and the .wasm file to
# apps/learner/public/assets/forge-sync/. Both are committed: the learner build doesn't
# need a Rust toolchain. Re-run after any change to rust/forge-sync.
set -euo pipefail
cd "$(dirname "$0")/.."

cargo build --manifest-path rust/Cargo.toml -p forge-sync-wasm --release --locked \
  --target wasm32-unknown-unknown
out=$(mktemp -d)
wasm-bindgen --target web --out-dir "$out" \
  rust/target/wasm32-unknown-unknown/release/forge_sync_wasm.wasm

glue=apps/learner/src/app/sync/wasm
mkdir -p "$glue" apps/learner/public/assets/forge-sync
# The app always passes the .wasm URL (assets/forge-sync/...), and Jest compiles this
# file as CommonJS, where `import.meta` is a syntax error: drop the default URL.
sed -e "s#new URL('forge_sync_wasm_bg.wasm', import.meta.url)#undefined#" \
  "$out/forge_sync_wasm.js" > "$glue/forge_sync_wasm.js"
cp "$out/forge_sync_wasm.d.ts" "$glue/forge_sync_wasm.d.ts"
if grep -q "import.meta" "$glue/forge_sync_wasm.js"; then
  echo "wasm-bindgen output changed: import.meta still present" >&2
  exit 1
fi
cp "$out/forge_sync_wasm_bg.wasm" apps/learner/public/assets/forge-sync/forge_sync_wasm_bg.wasm
rm -rf "$out"
echo "forge-sync wasm: $(wc -c < apps/learner/public/assets/forge-sync/forge_sync_wasm_bg.wasm) bytes"
