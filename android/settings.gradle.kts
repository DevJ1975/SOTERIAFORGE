// The Forge Immersive Android app (phones, tablets, foldables, Chromebooks).
//
// Two kinds of module live here:
//  - forgekit/*: plain Kotlin (JVM) libraries with the app's logic: the Rust core
//    bindings, the API client, sign-in, branding. They build and test anywhere a JDK
//    and Rust are installed, with no Android SDK, which keeps their tests fast.
//  - app: the Android application itself (Jetpack Compose). It needs the Android SDK.
//
// Build only the forgekit modules (no Android SDK on the machine, e.g. a cloud
// workspace) with:  ./gradlew -Pforge.jvmOnly=true test

pluginManagement {
    repositories {
        // Google's repository only serves Android and Google artifacts; asking it for
        // anything else just slows the build (and fails where it is not reachable).
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        // LiveKit's Android SDK (class video) depends on one audio-routing library,
        // com.github.davidliu:audioswitch, that is only published on JitPack. The
        // filter keeps every other lookup off JitPack, so a JitPack outage can only
        // ever break that one library.
        maven("https://jitpack.io") {
            content { includeGroup("com.github.davidliu") }
        }
    }
}

rootProject.name = "forge-android"

include(":forgekit:core")
include(":forgekit:api")
include(":forgekit:auth")
include(":forgekit:brand")
include(":forgekit:learn")
include(":forgekit:live")

if (providers.gradleProperty("forge.jvmOnly").orNull != "true") {
    include(":app")
}
