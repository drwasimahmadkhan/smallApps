plugins {
    kotlin("jvm") version "2.0.21"
}

val androidRoot = rootDir.parentFile
val apps = androidRoot.resolve("apps").listFiles { f -> f.isDirectory }?.sortedBy { it.name } ?: emptyList()
// Suites (android/suites/SLUG) add only a generated launcher of their own; their members are the apps above.
val suites = androidRoot.resolve("suites").listFiles { f -> f.isDirectory }?.sortedBy { it.name } ?: emptyList()

kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
java { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }

sourceSets {
    main { kotlin.srcDirs(listOf(androidRoot.resolve("common/src/main/logic")) + apps.map { it.resolve("src/main/logic") }) }
    // src/jvmTest holds tests that need desktop-only Java classes (Java2D), so they run here and not in the Android unit tests.
    test { kotlin.srcDirs(listOf(androidRoot.resolve("common/src/test/java")) + apps.map { it.resolve("src/test/java") } + apps.map { it.resolve("src/jvmTest/java") }) }
    create("ui") {
        kotlin.srcDirs(listOf(androidRoot.resolve("common/src/main/java"), androidRoot.resolve("features/reminders/java")) +
            apps.map { it.resolve("src/main/java") } + suites.map { it.resolve("src/main/java") })
        compileClasspath += sourceSets["main"].output
    }
}

val uiCompileOnly by configurations.getting

dependencies {
    testImplementation("junit:junit:4.13.2")
    // Public API stubs of android.* (framework views only). Real APKs are built by AGP in CI.
    uiCompileOnly("com.google.android:android:4.1.1.4")
}

tasks.test { useJUnit(); testLogging { events("failed"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL } }
tasks.check { dependsOn("compileUiKotlin") }
