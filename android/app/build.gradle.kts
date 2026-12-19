import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// The Forge Immersive Android app: phones, tablets, foldables and Chromebooks.
// Package `com.soteriaforge.learner` is the same id as the iPhone/iPad app's bundle and
// can never change once the app is on Google Play.

plugins {
    // Android Gradle plugin 9 compiles Kotlin itself ("built-in Kotlin"), so there is no
    // separate kotlin-android plugin here; Compose and serialization are compiler plugins.
    id("com.android.application")
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.soteriaforge.learner"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.soteriaforge.learner"
        // Android 10: nearly every phone in use and the rugged devices sold in the last
        // five years (see android/README.md for why).
        minSdk = 29
        // Google Play has required API 36 for new apps and updates since 31 Aug 2026.
        targetSdk = 36
        // Raise both for every upload, and add an entry to android/CHANGELOG.md.
        versionCode = 6
        versionName = "0.6.0"

        // The API the app talks to. A debug build can be pointed at staging from the
        // command line: ./gradlew installDebug -Pforge.api=https://api-staging.example
        val api = providers.gradleProperty("forge.api").orElse("https://api.soteriaforge.online").get()
        buildConfigField("String", "FORGE_API", "\"$api\"")

        // Firebase Cloud Messaging, for notifications only. These four values come from
        // the Firebase console (Project settings > Your apps > Android). They are not
        // secrets (Google ships them inside every app), but they belong to the Play
        // release, so they are passed in rather than committed:
        //   ./gradlew bundleRelease -Pforge.fcm.appId=1:...:android:... -Pforge.fcm.projectId=...
        //       -Pforge.fcm.apiKey=AIza... -Pforge.fcm.senderId=1234567890
        // Or put them in ~/.gradle/gradle.properties. Without them the app simply has no
        // push; everything else works. docs/android-push.md has the steps.
        listOf("appId", "projectId", "apiKey", "senderId").forEach { name ->
            val value = providers.gradleProperty("forge.fcm.$name").orElse("").get()
            buildConfigField("String", "FCM_${name.replace(Regex("([A-Z])"), "_$1").uppercase()}", "\"$value\"")
        }

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // The upload key. Google Play re-signs the app with its own app-signing key (Play App
    // Signing), so this key only proves an upload came from us, and Google can reset it
    // if it's lost. It never goes in git: the four values come from
    // ~/.gradle/gradle.properties (or -P on the command line), and the .jks file sits
    // outside the repository. Without them `bundleRelease` still builds, unsigned, which
    // is what CI does. Making the key: docs/play-store.md, "Upload key".
    val upload = providers.gradleProperty("forge.upload.storeFile").orNull
    signingConfigs {
        if (upload != null) {
            create("upload") {
                storeFile = file(upload)
                storePassword = providers.gradleProperty("forge.upload.storePassword").get()
                keyAlias = providers.gradleProperty("forge.upload.keyAlias").orElse("upload").get()
                keyPassword = providers.gradleProperty("forge.upload.keyPassword").get()
            }
        }
    }

    buildTypes {
        release {
            if (upload != null) signingConfig = signingConfigs.getByName("upload")
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        // Robolectric runs Compose screens on the JVM (fast, no emulator) and needs the
        // merged resources.
        unitTests.isIncludeAndroidResources = true
        unitTests.all { it.systemProperty("robolectric.logging", "stdout") }
    }

    packaging {
        // JNA's .aar carries its stub for every CPU it ever supported. The Rust core is
        // built for arm64, armv7 and x86_64 only, so drop the rest: a phone on another CPU
        // would get the stub but no lesson engine. (x86_64 covers Chromebooks and emulators.)
        jniLibs.excludes += setOf("lib/armeabi/**", "lib/mips/**", "lib/mips64/**", "lib/x86/**")
    }

    lint {
        abortOnError = true
        checkDependencies = true
        // Fails the build once targetSdk is below what Google Play accepts. (OldTargetApi,
        // "a newer API exists", stays a warning: we move to a new API on purpose, after
        // testing, not the day it ships.)
        fatal += "ExpiredTargetSdkVersion"
        warning += "OldTargetApi"
    }
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

// ---------------------------------------------------------------- the Rust core

// The Rust core (rust/forge-native) compiled for each Android CPU with cargo-ndk, into
// src/main/jniLibs (ignored by git), where Android packs it into the APK. forgekit:core
// already has the Kotlin side. Needs: rustup targets, `cargo install cargo-ndk`, and the
// Android NDK (ANDROID_NDK_HOME). android/README.md has the one-time setup.
val rustDir = rootDir.resolve("../rust")
val jniLibsDir = layout.projectDirectory.dir("src/main/jniLibs")
val buildRustAndroid = tasks.register<Exec>("buildRustAndroid") {
    description = "Builds rust/forge-native for Android (arm64, armv7, x86_64) with cargo-ndk."
    workingDir = rustDir
    commandLine(
        "cargo", "ndk",
        "-t", "arm64-v8a", "-t", "armeabi-v7a", "-t", "x86_64",
        "--platform", "29",
        "-o", jniLibsDir.asFile.absolutePath,
        "build", "--locked", "--release", "-p", "forge-native", "--lib",
    )
    inputs.dir(rustDir.resolve("forge-native/src"))
    inputs.dir(rustDir.resolve("forge-deck/src"))
    inputs.dir(rustDir.resolve("forge-sync/src"))
    inputs.file(rustDir.resolve("Cargo.lock"))
    outputs.dir(jniLibsDir)
}
tasks.named("preBuild") { dependsOn(buildRustAndroid) }

// ---------------------------------------------------------------- scene kits

// The scene kits a live class is drawn on (the forklift bay, the 360 loading dock). The
// app reads the Rust test fixtures themselves, so the server, the Rust tests, the iPad
// and Android can never disagree about where an anchor is.
val kitsDir = layout.buildDirectory.dir("generated/kits")
val copyKits = tasks.register<Sync>("copyKits") {
    from(rootDir.resolve("../rust/forge-deck/tests/fixtures/immersive")) { include("*.kit.json") }
    into(kitsDir.map { it.dir("kits") })
}
android.sourceSets.getByName("main").assets.directories.add(kitsDir.get().asFile.absolutePath)
tasks.named("preBuild") { dependsOn(copyKits) }

dependencies {
    // The core's JNA is the desktop jar; on Android we need JNA's .aar instead.
    implementation(project(":forgekit:core")) { exclude(group = "net.java.dev.jna") }
    implementation(libs.jna.android) { artifact { type = "aar" } }
    implementation(project(":forgekit:api"))
    implementation(project(":forgekit:auth"))
    implementation(project(":forgekit:brand"))
    implementation(project(":forgekit:learn"))
    implementation(project(":forgekit:live")) { exclude(group = "net.java.dev.jna") }

    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    // Passkeys and saved passwords (Credential Manager; the Play services part does the
    // work on Android 13 and older).
    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play)
    implementation(libs.media3.exoplayer)
    implementation(libs.media3.ui)
    implementation(libs.androidx.webkit)
    implementation(libs.coil.compose)
    implementation(libs.coil.network.okhttp)
    implementation(libs.androidx.window)
    implementation(libs.play.code.scanner)
    // Notifications through Firebase Cloud Messaging (delivery only: no Analytics,
    // no Crashlytics). The BOM keeps the Firebase libraries in step.
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    // Class video (LiveKit). Only the live class screen touches it.
    implementation(libs.livekit.android)

    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material3.adaptive.navigation.suite)
    debugImplementation(libs.compose.ui.tooling)
    debugImplementation(libs.compose.ui.test.manifest)

    testImplementation(libs.junit4)
    testImplementation(libs.robolectric)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
}
