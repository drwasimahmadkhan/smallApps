package com.smallapps.common

/**
 * The Android permissions an app may ask for, through `android/apps/SLUG/permissions.txt`.
 *
 * The same rules are applied in three places, which must stay in step:
 *  - here (tested in PermissionsTest, and used for the friendly names shown on screen),
 *  - android/build.gradle.kts (adds the `<uses-permission>` lines to the app's manifest; the build fails otherwise),
 *  - android/tools/apps.py check (run in CI).
 *
 * File format: one full permission name per line ("android.permission.RECORD_AUDIO"). Blank lines and
 * text after a # are ignored. A name outside [ALLOWED] is refused, and ACCESS_FINE_LOCATION needs
 * ACCESS_COARSE_LOCATION listed too (Android 12 and later ignore a request for fine location alone).
 */
object Permissions {
    const val RECORD_AUDIO = "android.permission.RECORD_AUDIO"
    const val FINE_LOCATION = "android.permission.ACCESS_FINE_LOCATION"
    const val COARSE_LOCATION = "android.permission.ACCESS_COARSE_LOCATION"
    const val CAMERA = "android.permission.CAMERA"
    const val POST_NOTIFICATIONS = "android.permission.POST_NOTIFICATIONS"
    const val VIBRATE = "android.permission.VIBRATE"

    val ALLOWED = listOf(RECORD_AUDIO, FINE_LOCATION, COARSE_LOCATION, CAMERA, POST_NOTIFICATIONS, VIBRATE)

    /** The permission names in a permissions.txt, in file order without repeats; IllegalArgumentException if one is not allowed. */
    fun parse(text: String): List<String> {
        val names = text.lines().map { it.substringBefore('#').trim() }.filter { it.isNotEmpty() }.distinct()
        val bad = names.filter { it !in ALLOWED }
        require(bad.isEmpty()) {
            "permissions.txt: not allowed: ${bad.joinToString(", ")}. Allowed (one per line): ${ALLOWED.joinToString(", ")}"
        }
        require(FINE_LOCATION !in names || COARSE_LOCATION in names) {
            "permissions.txt: $FINE_LOCATION needs $COARSE_LOCATION on its own line too (Android 12+ asks for both together)"
        }
        return names
    }

    /** Words for a permission in a sentence such as "This app needs the microphone". */
    fun describe(name: String): String = when (name) {
        RECORD_AUDIO -> "the microphone"
        FINE_LOCATION -> "precise location (GPS)"
        COARSE_LOCATION -> "approximate location"
        CAMERA -> "the camera"
        POST_NOTIFICATIONS -> "notifications"
        VIBRATE -> "vibration"
        else -> name.substringAfterLast('.').lowercase().replace('_', ' ')
    }
}
