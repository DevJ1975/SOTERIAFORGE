import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// forgekit:auth is every way a learner signs in (password, authenticator code, email
// code, shared-tablet username + PIN, and passkeys from phase 1) on top of forgekit:api.
// Plain Kotlin; the app supplies the encrypted token store. Mirrors ForgeKit ForgeAuth.

plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.kotlin.serialization)
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

dependencies {
    api(project(":forgekit:api"))

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test { useJUnitPlatform() }
