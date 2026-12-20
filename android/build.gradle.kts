import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.dsl.LibraryExtension
import groovy.json.JsonSlurper
import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.tasks.KotlinCompile

plugins {
    id("com.android.application") version "8.13.2" apply false
    id("com.android.library") version "8.13.2" apply false
    id("org.jetbrains.kotlin.android") version "2.2.21" apply false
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
            // Release lint is intentionally part of the build (lintVitalRelease), and all checks are enabled.
            lint { abortOnError = true; checkReleaseBuilds = true }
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
