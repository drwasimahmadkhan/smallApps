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
    "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.ACCESS_NOTIFICATION_POLICY",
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
    if ("android.permission.ACCESS_BACKGROUND_LOCATION" in names && "android.permission.ACCESS_FINE_LOCATION" !in names) {
        throw GradleException("$file: android.permission.ACCESS_BACKGROUND_LOCATION needs android.permission.ACCESS_FINE_LOCATION too")
    }
    return names
}

// Shared features an app may list in android/apps/SLUG/features.txt, one short name per line (# starts a comment).
// The same list lives in common/src/main/logic/com/smallapps/common/Permissions.kt (FEATURES) and tools/apps.py: keep all three in step.
// "reminders": the shared reminder notifications (features/reminders/java/com/smallapps/common/ReminderEngine.kt), which fire
// while the app is closed. Each feature adds these permissions to the manifest:
val featurePermissions = mapOf(
    "reminders" to listOf("android.permission.POST_NOTIFICATIONS", "android.permission.RECEIVE_BOOT_COMPLETED"),
)

// ... and these components inside <application>. The alarm receiver is not exported: only this app's own alarm (an explicit
// PendingIntent) reaches it. The restart receiver must be exported to get the system's boot, update and clock-change
// broadcasts (all protected, so only the system can send them, and all allowed for manifest receivers on Android 8+);
// it also ignores any other action.
val featureComponents = mapOf(
    "reminders" to listOf(
        "        <receiver",
        "            android:name=\"com.smallapps.common.ReminderReceiver\"",
        "            android:exported=\"false\" />",
        "        <receiver",
        "            android:name=\"com.smallapps.common.ReminderRestartReceiver\"",
        "            android:exported=\"true\">",
        "            <intent-filter>",
        "                <action android:name=\"android.intent.action.BOOT_COMPLETED\" />",
        "                <action android:name=\"android.intent.action.MY_PACKAGE_REPLACED\" />",
        "                <action android:name=\"android.intent.action.TIME_SET\" />",
        "                <action android:name=\"android.intent.action.TIMEZONE_CHANGED\" />",
        "            </intent-filter>",
        "        </receiver>",
    ).joinToString("\n", postfix = "\n"),
)

fun appFeatures(file: java.io.File): List<String> {
    val names = file.readLines().map { it.substringBefore('#').trim() }.filter { it.isNotEmpty() }.distinct()
    val bad = names.filter { it !in featurePermissions }
    if (bad.isNotEmpty()) {
        throw GradleException("$file: feature not allowed: ${bad.joinToString(", ")}. Allowed, one per line: ${featurePermissions.keys.joinToString(", ")}")
    }
    return names
}

// The shared manifest with the app's <uses-permission> lines added before <application> and its features' components
// added before </application>; rewritten only when it changes. With no features the result is the same as before features existed.
fun manifestWithPermissions(template: java.io.File, permissions: List<String>, out: java.io.File, features: List<String> = emptyList()): java.io.File {
    val xml = template.readText()
    val app = xml.indexOf("<application")
    if (app < 0) throw GradleException("$template: no <application> element")
    val at = xml.lastIndexOf('\n', app) + 1
    val lines = permissions.joinToString("") { "    <uses-permission android:name=\"$it\" />\n" } +
        permissions.mapNotNull { impliedFeatures[it] }.distinct()
            .joinToString("") { "    <uses-feature android:name=\"$it\" android:required=\"false\" />\n" }
    var text = xml.substring(0, at) + lines + xml.substring(at)
    if (features.isNotEmpty()) {
        val close = text.lastIndexOf("</application>")
        if (close < 0) throw GradleException("$template: no </application> element")
        val lineStart = text.lastIndexOf('\n', close) + 1
        text = text.substring(0, lineStart) + features.joinToString("") { featureComponents.getValue(it) } + text.substring(lineStart)
    }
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
        // An app with its own permissions.txt or features.txt gets a copy of the shared manifest with those permissions
        // and feature components added (kept in android/build/, which a module's clean task does not delete); every
        // other app uses the template as before.
        val template = rootDir.resolve("app-template/AndroidManifest.xml")
        val permissionsFile = projectDir.resolve("permissions.txt")
        val featuresFile = projectDir.resolve("features.txt")
        val featureNames = if (featuresFile.isFile) appFeatures(featuresFile) else emptyList()
        val appManifest = if (permissionsFile.isFile || featuresFile.isFile) {
            val own = if (permissionsFile.isFile) appPermissions(permissionsFile) else emptyList()
            val all = (own + featureNames.flatMap { featurePermissions.getValue(it) }).distinct()
            manifestWithPermissions(template, all, rootDir.resolve("build/generated-manifests/$name/AndroidManifest.xml"), featureNames)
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
                // The reminder notification icon, only for apps with the "reminders" feature.
                // The reminder code itself is compiled into those apps only, so lint never sees notification code in
                // an app that lacks the POST_NOTIFICATIONS permission.
                if ("reminders" in featureNames) {
                    res.srcDirs(rootDir.resolve("app-template/res-reminders"))
                    java.srcDirs(rootDir.resolve("features/reminders/java"))
                }
            }
            // Release signing comes from environment variables so no keystore or password is committed:
            // RELEASE_KEYSTORE_PATH (absolute, or relative to android/), RELEASE_KEYSTORE_PASSWORD,
            // RELEASE_KEY_ALIAS and RELEASE_KEY_PASSWORD. When they are absent or incomplete the release
            // variant falls back to the debug signing config so ordinary and CI builds still install.
            val keystorePath = System.getenv("RELEASE_KEYSTORE_PATH")?.takeIf { it.isNotBlank() }
            val keystorePassword = System.getenv("RELEASE_KEYSTORE_PASSWORD")?.takeIf { it.isNotBlank() }
            val keyAlias = System.getenv("RELEASE_KEY_ALIAS")?.takeIf { it.isNotBlank() }
            val keyPassword = System.getenv("RELEASE_KEY_PASSWORD")?.takeIf { it.isNotBlank() }
            val missingSigningVars = listOf(
                "RELEASE_KEYSTORE_PATH" to keystorePath,
                "RELEASE_KEYSTORE_PASSWORD" to keystorePassword,
                "RELEASE_KEY_ALIAS" to keyAlias,
                "RELEASE_KEY_PASSWORD" to keyPassword,
            ).filter { it.second == null }.map { it.first }
            val keystoreFile = keystorePath?.let { rootProject.file(it) }
            val useReleaseSigning = missingSigningVars.isEmpty() && keystoreFile != null && keystoreFile.isFile
            if (!useReleaseSigning && !rootProject.extra.has("releaseSigningFallbackLogged")) {
                rootProject.extra["releaseSigningFallbackLogged"] = true
                val reason = when {
                    missingSigningVars.isNotEmpty() -> "missing env ${missingSigningVars.joinToString(", ")}"
                    else -> "keystore file not found"
                }
                logger.warn("Release signing not configured ($reason); release builds fall back to debug signing.")
            }
            if (useReleaseSigning) {
                signingConfigs.create("release") {
                    storeFile = keystoreFile
                    storePassword = keystorePassword
                    this.keyAlias = keyAlias
                    this.keyPassword = keyPassword
                }
            }
            buildTypes {
                getByName("release") {
                    isMinifyEnabled = true
                    isShrinkResources = true
                    proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
                    signingConfig = if (useReleaseSigning) signingConfigs.getByName("release") else signingConfigs.getByName("debug")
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
