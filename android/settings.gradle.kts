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
