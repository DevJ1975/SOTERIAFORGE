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
        .library(name: "ForgeLive", targets: ["ForgeLive"]),
        .library(name: "ForgeStage", targets: ["ForgeStage"]),
        .library(name: "ForgeBrand", targets: ["ForgeBrand"]),
        .library(name: "ForgeLearn", targets: ["ForgeLearn"]),
        .library(name: "ForgeStudio", targets: ["ForgeStudio"]),
    ],
    targets: [
        // forge-deck and forge-sync (Rust), built by the script into an XCFramework.
        .binaryTarget(name: "ForgeCoreFFI", path: "Frameworks/ForgeCoreFFI.xcframework"),
        // The generated UniFFI bindings (Generated/) plus Swift types for what they return.
        .target(name: "ForgeCore", dependencies: ["ForgeCoreFFI"]),
        .target(name: "ForgeAPI"),
        .target(name: "ForgeAuth", dependencies: ["ForgeAPI"]),
        // Live sessions: join codes, the pointer, server-sent events.
        .target(name: "ForgeLive", dependencies: ["ForgeAPI", "ForgeCore"]),
        // Lessons taken on your own: My training, the player, offline lessons and outbox.
        .target(name: "ForgeLearn", dependencies: ["ForgeAPI", "ForgeCore", "ForgeLive"]),
        // The Mac studio: editing lessons with edit ops, publishing, Hazard Boards.
        .target(name: "ForgeStudio", dependencies: ["ForgeAPI", "ForgeCore", "ForgeLive", "ForgeLearn"]),
        // Soteria Forge branding: design tokens, tenant re-branding, the shield, controls.
        .target(name: "ForgeBrand"),
        // The SwiftUI scene renderer both apps draw lessons with.
        .target(name: "ForgeStage", dependencies: ["ForgeCore", "ForgeBrand"], resources: [.copy("Kits")]),
        .testTarget(
            name: "ForgeCoreTests",
            dependencies: ["ForgeCore"],
            resources: [.copy("Fixtures")]
        ),
        .testTarget(name: "ForgeAPITests", dependencies: ["ForgeAPI", "ForgeAuth"]),
        .testTarget(name: "ForgeLiveTests", dependencies: ["ForgeLive", "ForgeStage", "ForgeCore"]),
        .testTarget(name: "ForgeBrandTests", dependencies: ["ForgeBrand"]),
        .testTarget(name: "ForgeLearnTests", dependencies: ["ForgeLearn", "ForgeLive", "ForgeAPI", "ForgeCore"]),
        .testTarget(name: "ForgeStudioTests", dependencies: ["ForgeStudio", "ForgeCore"]),
    ],
    swiftLanguageModes: [.v6]
)
