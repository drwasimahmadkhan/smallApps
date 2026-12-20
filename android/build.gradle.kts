import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.dsl.LibraryExtension
import groovy.json.JsonSlurper
import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.tasks.KotlinCompile

plugins {
    id("com.android.application") version "8.7.3" apply false
    id("com.android.library") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
}

// Catalog entry for an app folder (name shown on the launcher).
fun appTitle(slug: String): String {
    @Suppress("UNCHECKED_CAST")
    val data = JsonSlurper().parse(rootDir.resolve("../catalog/ideas.json")) as Map<String, Any>
    @Suppress("UNCHECKED_CAST")
    val ideas = data["ideas"] as List<Map<String, Any>>
    return ideas.first { it["platform"] == "android" && it["slug"] == slug }["name"] as String
}

fun packageOf(slug: String) = slug.replace("-", "").replace(Regex("^(\\d)"), "a$1")

subprojects {
    // ":apps" is only the folder that holds the app modules; it has no build of its own.
    if (path == ":apps") return@subprojects
    val isApp = path.startsWith(":apps:")
    if (isApp) apply(plugin = "com.android.application") else apply(plugin = "com.android.library")
    apply(plugin = "org.jetbrains.kotlin.android")

    tasks.withType<KotlinCompile>().configureEach {
        compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
    }

    if (isApp) {
        extensions.configure<ApplicationExtension> {
            val pkg = packageOf(name)
            namespace = "com.smallapps.$pkg"
            compileSdk = 35
            defaultConfig {
                applicationId = "com.smallapps.$pkg"
                minSdk = 26
                targetSdk = 35
                versionCode = 1
                versionName = "1.0"
                resValue("string", "app_name", appTitle(name))
            }
            sourceSets.getByName("main") {
                manifest.srcFile(rootDir.resolve("app-template/AndroidManifest.xml"))
                java.srcDirs("src/main/logic")
                res.srcDirs(rootDir.resolve("app-template/res"))
            }
            buildTypes {
                getByName("release") {
                    isMinifyEnabled = false
                    // Unsigned-by-default builds are signed with the debug key so they install for testing.
                    signingConfig = signingConfigs.getByName("debug")
                }
            }
            compileOptions {
                sourceCompatibility = JavaVersion.VERSION_17
                targetCompatibility = JavaVersion.VERSION_17
            }
            lint { abortOnError = true; checkReleaseBuilds = false; disable += setOf("GradleDependency", "OldTargetApi", "SetTextI18n", "HardcodedText") }
        }
        dependencies {
            add("implementation", project(":common"))
            add("testImplementation", "junit:junit:4.13.2")
        }
    } else {
        extensions.configure<LibraryExtension> {
            namespace = "com.smallapps.common"
            compileSdk = 35
            defaultConfig { minSdk = 26 }
            sourceSets.getByName("main") { java.srcDirs("src/main/logic") }
            compileOptions {
                sourceCompatibility = JavaVersion.VERSION_17
                targetCompatibility = JavaVersion.VERSION_17
            }
            testOptions { unitTests.isIncludeAndroidResources = true }
        }
        dependencies {
            add("testImplementation", "junit:junit:4.13.2")
            add("testImplementation", "org.robolectric:robolectric:4.14.1")
        }
    }
}
