pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "smallApps-android"

include(":common")
// Every folder in apps/ is an app module: no manual registration needed.
file("apps").listFiles { f -> f.isDirectory && File(f, "src").isDirectory }
    ?.sortedBy { it.name }
    ?.forEach { include(":apps:${it.name}") }
// Every folder in suites/ with a suite.txt is a suite app: one APK that bundles the apps of one category (see build.gradle.kts).
file("suites").listFiles { f -> f.isDirectory && File(f, "suite.txt").isFile }
    ?.sortedBy { it.name }
    ?.forEach { include(":suites:${it.name}") }
