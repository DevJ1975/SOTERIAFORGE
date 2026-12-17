// Plugin versions live in gradle/libs.versions.toml. They are declared here once
// (`apply false`) so every module shares one copy of each plugin; each module applies
// what it needs.
//
// The Android Gradle plugin goes on the classpath only when the app module is part of
// the build. A JVM-only build (`-Pforge.jvmOnly=true`, see settings.gradle.kts) then
// never needs Google's Maven repository or the Android SDK.
buildscript {
    val jvmOnly = providers.gradleProperty("forge.jvmOnly").orNull == "true"
    dependencies {
        if (!jvmOnly) classpath(libs.android.gradle)
    }
}

plugins {
    alias(libs.plugins.kotlin.jvm) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
