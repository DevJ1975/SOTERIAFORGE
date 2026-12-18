import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// forgekit:api is the Forge API client: bearer tokens, the X-Forge-Tenant header, one
// token refresh on a 401, and the JSON models. Plain Kotlin (OkHttp + coroutines), so
// its tests run on any JVM against a fake server. Mirrors apple/ForgeKit ForgeAPI.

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
    api(libs.okhttp)
    api(libs.kotlinx.coroutines.core)
    api(libs.kotlinx.serialization.json)

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test { useJUnitPlatform() }
