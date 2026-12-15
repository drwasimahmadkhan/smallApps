// Fast JVM-only check of every Android app without the Android SDK:
//  - compiles + unit-tests all pure logic (common + apps/*/src/main/logic)
//  - compile-checks the Activity code against the public android.* API stubs
rootProject.name = "smallApps-jvm-check"
dependencyResolutionManagement { repositories { mavenCentral() } }
