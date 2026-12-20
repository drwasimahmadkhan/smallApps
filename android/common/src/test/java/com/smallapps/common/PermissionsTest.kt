package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class PermissionsTest {
    @Test fun readsAllowedNamesWithCommentsAndBlanks() {
        val text = "# microphone for the meter\nandroid.permission.RECORD_AUDIO\n\n  android.permission.VIBRATE  # buzz\nandroid.permission.RECORD_AUDIO\n"
        assertEquals(listOf("android.permission.RECORD_AUDIO", "android.permission.VIBRATE"), Permissions.parse(text))
        assertEquals(emptyList<String>(), Permissions.parse("\n# nothing\n"))
    }

    @Test fun fineLocationNeedsCoarseToo() {
        val both = Permissions.parse("android.permission.ACCESS_FINE_LOCATION\nandroid.permission.ACCESS_COARSE_LOCATION")
        assertEquals(2, both.size)
        val e = assertThrows(IllegalArgumentException::class.java) { Permissions.parse("android.permission.ACCESS_FINE_LOCATION") }
        assertTrue(e.message!!.contains("ACCESS_COARSE_LOCATION"))
    }

    @Test fun refusesNamesOutsideTheList() {
        val e = assertThrows(IllegalArgumentException::class.java) { Permissions.parse("android.permission.READ_CONTACTS") }
        assertTrue(e.message!!.contains("not allowed: android.permission.READ_CONTACTS"))
        // A short name is not accepted either: the manifest needs the full name.
        assertThrows(IllegalArgumentException::class.java) { Permissions.parse("RECORD_AUDIO") }
        assertThrows(IllegalArgumentException::class.java) { Permissions.parse("android.permission.INTERNET") }
    }

    @Test fun backgroundLocationAndDoNotDisturbAccess() {
        val names = Permissions.parse("android.permission.ACCESS_FINE_LOCATION\nandroid.permission.ACCESS_COARSE_LOCATION\n" +
            "android.permission.ACCESS_BACKGROUND_LOCATION\nandroid.permission.ACCESS_NOTIFICATION_POLICY")
        assertEquals(4, names.size)
        // Background location is only ever granted on top of location while in use, so it cannot be listed alone.
        val e = assertThrows(IllegalArgumentException::class.java) { Permissions.parse("android.permission.ACCESS_BACKGROUND_LOCATION") }
        assertTrue(e.message!!.contains("ACCESS_FINE_LOCATION"))
        assertEquals("switching Do Not Disturb", Permissions.describe(Permissions.NOTIFICATION_POLICY))
    }

    @Test fun friendlyNames() {
        assertEquals("the microphone", Permissions.describe(Permissions.RECORD_AUDIO))
        assertEquals("precise location (GPS)", Permissions.describe(Permissions.FINE_LOCATION))
        assertEquals("body sensors", Permissions.describe("android.permission.BODY_SENSORS"))
    }

    @Test fun readsFeatures() {
        assertEquals(listOf("reminders"), Permissions.parseFeatures("# notifications while closed\nreminders\n  reminders  # again\n"))
        assertEquals(emptyList<String>(), Permissions.parseFeatures(""))
        val e = assertThrows(IllegalArgumentException::class.java) { Permissions.parseFeatures("alarms") }
        assertTrue(e.message!!.contains("not allowed: alarms"))
        // A permission is not a feature: it belongs in permissions.txt.
        assertThrows(IllegalArgumentException::class.java) { Permissions.parseFeatures("android.permission.POST_NOTIFICATIONS") }
        // The boot permission comes only with the reminder feature (which also adds its receiver), never on its own.
        assertThrows(IllegalArgumentException::class.java) { Permissions.parse("android.permission.RECEIVE_BOOT_COMPLETED") }
    }

    @Test fun featurePermissionsJoinTheAppsOwn() {
        assertEquals(listOf("android.permission.POST_NOTIFICATIONS", "android.permission.RECEIVE_BOOT_COMPLETED"),
            Permissions.manifestPermissions(emptyList(), listOf("reminders")))
        assertEquals(listOf("android.permission.VIBRATE", "android.permission.POST_NOTIFICATIONS", "android.permission.RECEIVE_BOOT_COMPLETED"),
            Permissions.manifestPermissions(listOf("android.permission.VIBRATE", "android.permission.POST_NOTIFICATIONS"), listOf("reminders")))
        assertEquals(listOf("android.permission.CAMERA"), Permissions.manifestPermissions(listOf("android.permission.CAMERA"), emptyList()))
    }
}
