//! `cargo run -p forge-apple --features bindgen --bin uniffi-bindgen -- generate ...`
//! writes the Swift bindings (see scripts/build-apple-xcframework.sh).
fn main() {
    uniffi::uniffi_bindgen_main()
}
