import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// forgekit:learn is what a learner does once signed in: their courses, progress and
// the app-update check, and (phase 2) lessons, offline saving and the sync queue. Plain
// Kotlin on top of forgekit:api, tested against a fake server. Mirrors ForgeKit ForgeLearn.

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
    testImplementation(project(":forgekit:auth"))
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test { useJUnitPlatform() }
