#!/usr/bin/env bash
# Build the Rust core (rust/forge-native: forge-deck + forge-sync) for Apple platforms and
# write what ForgeKit needs:
#   apple/ForgeKit/Frameworks/ForgeCoreFFI.xcframework   (iOS device, iOS simulator, macOS)
#   apple/ForgeKit/Sources/ForgeCore/Generated/forge_core.swift   (UniFFI bindings)
# macOS only (needs Xcode's xcodebuild and lipo). Usage: scripts/build-apple-xcframework.sh [--debug]
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
profile=release
cargo_flag=--release
if [[ "${1:-}" == "--debug" ]]; then
  profile=debug
  cargo_flag=
fi

targets=(aarch64-apple-ios aarch64-apple-ios-sim x86_64-apple-ios aarch64-apple-darwin x86_64-apple-darwin)
rustup target add "${targets[@]}" >/dev/null

cd "$root/rust"
for t in "${targets[@]}"; do
  echo "building forge-native for $t"
  cargo build --locked -p forge-native --lib $cargo_flag --target "$t"
done

out="$root/apple/ForgeKit"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "generating Swift bindings"
cargo run --locked -q -p forge-native --features bindgen --bin uniffi-bindgen -- generate \
  --library "target/aarch64-apple-darwin/$profile/libforge_native.dylib" \
  --language swift --out-dir "$work/gen"

mkdir -p "$work/headers" "$work/ios" "$work/sim" "$work/mac"
cp "$work/gen/forge_coreFFI.h" "$work/headers/"
cp "$work/gen/forge_coreFFI.modulemap" "$work/headers/module.modulemap"

lib() { echo "target/$1/$profile/libforge_native.a"; }
cp "$(lib aarch64-apple-ios)" "$work/ios/libforge_native.a"
lipo -create "$(lib aarch64-apple-ios-sim)" "$(lib x86_64-apple-ios)" -output "$work/sim/libforge_native.a"
lipo -create "$(lib aarch64-apple-darwin)" "$(lib x86_64-apple-darwin)" -output "$work/mac/libforge_native.a"

rm -rf "$out/Frameworks/ForgeCoreFFI.xcframework"
mkdir -p "$out/Frameworks"
xcodebuild -create-xcframework \
  -library "$work/ios/libforge_native.a" -headers "$work/headers" \
  -library "$work/sim/libforge_native.a" -headers "$work/headers" \
  -library "$work/mac/libforge_native.a" -headers "$work/headers" \
  -output "$out/Frameworks/ForgeCoreFFI.xcframework"

mkdir -p "$out/Sources/ForgeCore/Generated"
cp "$work/gen/forge_core.swift" "$out/Sources/ForgeCore/Generated/forge_core.swift"
echo "done: $out/Frameworks/ForgeCoreFFI.xcframework"
