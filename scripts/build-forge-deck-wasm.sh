#!/usr/bin/env bash
# Build the Forge Immersive lesson rules (rust/forge-deck-wasm) for the learner app.
#
# Needs the wasm32-unknown-unknown target and wasm-bindgen-cli at the same version as the
# wasm-bindgen crate in rust/Cargo.lock:
#   rustup target add wasm32-unknown-unknown
#   cargo install wasm-bindgen-cli --version <version from rust/Cargo.lock> --locked
#
# Writes the JS glue to apps/learner/src/app/pages/lesson/immersive/wasm/ and the .wasm
# file to apps/learner/public/assets/forge-deck/. Both are committed: the learner build
# doesn't need a Rust toolchain. Re-run after any change to rust/forge-deck that the web
# player uses (beat plans, lesson upgrade). The app loads it only for a format 2 lesson.
set -euo pipefail
cd "$(dirname "$0")/.."

cargo build --manifest-path rust/Cargo.toml -p forge-deck-wasm --release --locked \
  --target wasm32-unknown-unknown
out=$(mktemp -d)
wasm-bindgen --target web --out-dir "$out" \
  rust/target/wasm32-unknown-unknown/release/forge_deck_wasm.wasm

glue=apps/learner/src/app/pages/lesson/immersive/wasm
mkdir -p "$glue" apps/learner/public/assets/forge-deck
# The app always passes the .wasm URL (assets/forge-deck/...), and Jest compiles this
# file as CommonJS, where `import.meta` is a syntax error: drop the default URL.
sed -e "s#new URL('forge_deck_wasm_bg.wasm', import.meta.url)#undefined#" \
  "$out/forge_deck_wasm.js" > "$glue/forge_deck_wasm.js"
cp "$out/forge_deck_wasm.d.ts" "$glue/forge_deck_wasm.d.ts"
if grep -q "import.meta" "$glue/forge_deck_wasm.js"; then
  echo "wasm-bindgen output changed: import.meta still present" >&2
  exit 1
fi
cp "$out/forge_deck_wasm_bg.wasm" apps/learner/public/assets/forge-deck/forge_deck_wasm_bg.wasm
rm -rf "$out"
echo "forge-deck wasm: $(wc -c < apps/learner/public/assets/forge-deck/forge_deck_wasm_bg.wasm) bytes"
