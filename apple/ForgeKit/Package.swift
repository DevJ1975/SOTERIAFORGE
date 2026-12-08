// swift-tools-version: 6.0
// ForgeKit: the code the Forge Immersive Mac app and iPhone / iPad app share.
// Build the Rust core first: scripts/build-apple-xcframework.sh (see apple/README.md).

import PackageDescription

let package = Package(
    name: "ForgeKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "ForgeCore", targets: ["ForgeCore"]),
        .library(name: "ForgeAPI", targets: ["ForgeAPI"]),
        .library(name: "ForgeAuth", targets: ["ForgeAuth"]),
    ],
    targets: [
        // forge-deck and forge-sync (Rust), built by the script into an XCFramework.
        .binaryTarget(name: "ForgeCoreFFI", path: "Frameworks/ForgeCoreFFI.xcframework"),
        // The generated UniFFI bindings (Generated/) plus Swift types for what they return.
        .target(name: "ForgeCore", dependencies: ["ForgeCoreFFI"]),
        .target(name: "ForgeAPI"),
        .target(name: "ForgeAuth", dependencies: ["ForgeAPI"]),
        .testTarget(
            name: "ForgeCoreTests",
            dependencies: ["ForgeCore"],
            resources: [.copy("Fixtures")]
        ),
        .testTarget(name: "ForgeAPITests", dependencies: ["ForgeAPI", "ForgeAuth"]),
    ],
    swiftLanguageModes: [.v6]
)
