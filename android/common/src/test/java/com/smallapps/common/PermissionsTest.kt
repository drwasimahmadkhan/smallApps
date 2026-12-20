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

    @Test fun friendlyNames() {
        assertEquals("the microphone", Permissions.describe(Permissions.RECORD_AUDIO))
        assertEquals("precise location (GPS)", Permissions.describe(Permissions.FINE_LOCATION))
        assertEquals("body sensors", Permissions.describe("android.permission.BODY_SENSORS"))
    }
}
