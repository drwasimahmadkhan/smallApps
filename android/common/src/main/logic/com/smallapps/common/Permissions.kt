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
 *
 * Features: an app may also list shared features in `android/apps/SLUG/features.txt` (same format, short names
 * from [FEATURES]). "reminders" turns on the shared reminder notifications (ReminderEngine): the build adds the
 * permissions in [FEATURES] and the two reminder receivers to that app's manifest. Apps without the file are
 * built exactly as before. The feature list is kept in step in the same three places as the permissions.
 */
object Permissions {
    const val RECORD_AUDIO = "android.permission.RECORD_AUDIO"
    const val FINE_LOCATION = "android.permission.ACCESS_FINE_LOCATION"
    const val COARSE_LOCATION = "android.permission.ACCESS_COARSE_LOCATION"
    const val CAMERA = "android.permission.CAMERA"
    const val POST_NOTIFICATIONS = "android.permission.POST_NOTIFICATIONS"
    const val VIBRATE = "android.permission.VIBRATE"
    const val RECEIVE_BOOT_COMPLETED = "android.permission.RECEIVE_BOOT_COMPLETED"

    /** Shared reminder notifications that fire while the app is closed. */
    const val REMINDERS = "reminders"

    /** The features an app may list in features.txt, with the permissions each one adds to the app's manifest. */
    val FEATURES: Map<String, List<String>> = mapOf(REMINDERS to listOf(POST_NOTIFICATIONS, RECEIVE_BOOT_COMPLETED))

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

    /** The feature names in a features.txt, in file order without repeats; IllegalArgumentException if one is unknown. */
    fun parseFeatures(text: String): List<String> {
        val names = text.lines().map { it.substringBefore('#').trim() }.filter { it.isNotEmpty() }.distinct()
        val bad = names.filter { it !in FEATURES }
        require(bad.isEmpty()) {
            "features.txt: not allowed: ${bad.joinToString(", ")}. Allowed (one per line): ${FEATURES.keys.joinToString(", ")}"
        }
        return names
    }

    /** Every permission the app's manifest gets: its own [permissions], then those its [features] add, without repeats. */
    fun manifestPermissions(permissions: List<String>, features: List<String>): List<String> =
        (permissions + features.flatMap { FEATURES.getValue(it) }).distinct()

    /** Words for a permission in a sentence such as "This app needs the microphone". */
    fun describe(name: String): String = when (name) {
        RECORD_AUDIO -> "the microphone"
        FINE_LOCATION -> "precise location (GPS)"
        COARSE_LOCATION -> "approximate location"
        CAMERA -> "the camera"
        POST_NOTIFICATIONS -> "notifications"
        VIBRATE -> "vibration"
        RECEIVE_BOOT_COMPLETED -> "starting reminders again after the phone restarts"
        else -> name.substringAfterLast('.').lowercase().replace('_', ' ')
    }
}
