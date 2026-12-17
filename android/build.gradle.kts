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

// Permissions an app may list in android/apps/SLUG/permissions.txt, one full name per line (# starts a comment).
// The same rules live in common/src/main/logic/com/smallapps/common/Permissions.kt and tools/apps.py: keep all three in step.
val allowedPermissions = listOf(
    "android.permission.RECORD_AUDIO",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION",
    "android.permission.CAMERA",
    "android.permission.POST_NOTIFICATIONS",
    "android.permission.VIBRATE",
)

// Hardware a permission implies, declared as not required so the app still installs on phones without it.
val impliedFeatures = mapOf(
    "android.permission.RECORD_AUDIO" to "android.hardware.microphone",
    "android.permission.ACCESS_FINE_LOCATION" to "android.hardware.location.gps",
    "android.permission.CAMERA" to "android.hardware.camera",
)

fun appPermissions(file: java.io.File): List<String> {
    val names = file.readLines().map { it.substringBefore('#').trim() }.filter { it.isNotEmpty() }.distinct()
    val bad = names.filter { it !in allowedPermissions }
    if (bad.isNotEmpty()) {
        throw GradleException("$file: permission not allowed: ${bad.joinToString(", ")}. Allowed, one per line: ${allowedPermissions.joinToString(", ")}")
    }
    if ("android.permission.ACCESS_FINE_LOCATION" in names && "android.permission.ACCESS_COARSE_LOCATION" !in names) {
        throw GradleException("$file: android.permission.ACCESS_FINE_LOCATION needs android.permission.ACCESS_COARSE_LOCATION on its own line too")
    }
    return names
}

// The shared manifest with the app's <uses-permission> lines added before <application>; rewritten only when it changes.
fun manifestWithPermissions(template: java.io.File, permissions: List<String>, out: java.io.File): java.io.File {
    val xml = template.readText()
    val app = xml.indexOf("<application")
    if (app < 0) throw GradleException("$template: no <application> element")
    val at = xml.lastIndexOf('\n', app) + 1
    val lines = permissions.joinToString("") { "    <uses-permission android:name=\"$it\" />\n" } +
        permissions.mapNotNull { impliedFeatures[it] }.distinct()
            .joinToString("") { "    <uses-feature android:name=\"$it\" android:required=\"false\" />\n" }
    val text = xml.substring(0, at) + lines + xml.substring(at)
    out.parentFile.mkdirs()
    if (!out.isFile || out.readText() != text) out.writeText(text)
    return out
}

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
        // An app with its own permissions.txt gets a copy of the shared manifest with those permissions added
        // (kept in android/build/, which a module's clean task does not delete); every other app uses the template as before.
        val template = rootDir.resolve("app-template/AndroidManifest.xml")
        val permissionsFile = projectDir.resolve("permissions.txt")
        val appManifest = if (permissionsFile.isFile) {
            manifestWithPermissions(template, appPermissions(permissionsFile), rootDir.resolve("build/generated-manifests/$name/AndroidManifest.xml"))
        } else template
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
                manifest.srcFile(appManifest)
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
        }
        dependencies { add("testImplementation", "junit:junit:4.13.2") }
    }
}
