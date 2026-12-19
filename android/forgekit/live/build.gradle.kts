import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// forgekit:live is a learner's side of a live class (phase 4): joining by code, following
// the trainer's scene and beat over the server's event stream, answering, Hazard Board,
// the crew games and the class video's credentials. Plain Kotlin like the other forgekit
// modules, so the rules are tested on the JVM against a fake server and the real Rust
// lesson engine. Mirrors apple/ForgeKit/Sources/ForgeLive (learner parts only: presenting
// stays on the Mac app).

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
    // The beat plan (what is on screen at each beat) comes from the Rust core, the same
    // code the web, the iPad and the server run.
    api(project(":forgekit:core"))

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(project(":forgekit:auth"))
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test {
    useJUnitPlatform()
    // JNA loads the host copy of the Rust library that forgekit:core builds.
    dependsOn(":forgekit:core:buildRustHost")
    systemProperty("jna.library.path", rootDir.resolve("../rust/target/debug").absolutePath)
    // The tests plan beats of the forklift demo lesson with the real Rust core, so they
    // read the shared fixtures the Rust, Swift and Python tests use.
    systemProperty("forge.fixtures", rootDir.resolve("../rust/forge-deck/tests/fixtures/immersive").absolutePath)
}
