import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// forgekit:brand holds the Soteria Forge design tokens (colors, spacing, radii) as plain
// values. The app's Compose theme is built from them. A test checks every color against
// the web's tokens.css, the single source of truth for web, Swift and Android.

plugins {
    alias(libs.plugins.kotlin.jvm)
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

dependencies {
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test {
    useJUnitPlatform()
    systemProperty("forge.tokensCss", rootDir.resolve("../libs/ui/src/styles/forge/tokens.css").absolutePath)
}
