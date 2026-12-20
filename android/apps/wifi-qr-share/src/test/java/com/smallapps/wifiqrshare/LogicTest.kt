package com.smallapps.wifiqrshare

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    private fun code(m: Map<String, String>) = buildSpec().let { wifiCode(it.defaults() + m) }

    @Test fun defaultHomeNetwork() {
        // "WIFI:T:WPA;S:Home WiFi;P:khan2026!;;" = 5 + 6 + 12 + 12 + 1 = 36 bytes; 2-M holds 26, 3-M holds 42 -> version 3.
        val w = code(emptyMap())
        assertEquals("WIFI:T:WPA;S:Home WiFi;P:khan2026!;;", w.payload)
        val o = run()
        assertEquals("Version 3, 29 × 29 squares", o.items[3].second)
        assertEquals("9 characters (hidden)", o.items[2].second)
        assertEquals("WIFI:T:WPA;S:Home WiFi;P:••••••••;;", o.text)
        assertFalse(o.text!!.contains("khan2026"))
    }

    @Test fun specialCharactersAreEscaped() {
        assertEquals("a\\;b\\,c\\:d\\\\e\\\"f", wifiEscape("a;b,c:d\\e\"f"))
        val w = code(mapOf("ssid" to "Ali's; Net", "password" to "p:ss,word"))
        assertEquals("WIFI:T:WPA;S:Ali's\\; Net;P:p\\:ss\\,word;;", w.payload)
    }

    @Test fun openHiddenWepAndWpa3() {
        assertEquals("WIFI:T:nopass;S:Cafe;H:true;;",
            code(mapOf("ssid" to "Cafe", "password" to "", "security" to SECURITY[3], "hidden" to "true")).payload)
        assertEquals("WIFI:T:WEP;S:Old;P:12345;;", code(mapOf("ssid" to "Old", "password" to "12345", "security" to SECURITY[2])).payload)
        assertEquals("WIFI:T:SAE;S:New;P:longpassword;;", code(mapOf("ssid" to "New", "password" to "longpassword", "security" to SECURITY[1])).payload)
        // A 64-digit hex key is a raw WPA key and is allowed.
        checkPassword("WPA", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
        assertTrue(run(mapOf("password" to "", "security" to SECURITY[3])).items[2].second == "None")
    }

    @Test fun spacesInTheNameAreKeptButFlagged() {
        val o = run(mapOf("ssid" to "Home "))
        assertEquals("WIFI:T:WPA;S:Home ;P:••••••••;;", o.text)
        assertTrue(o.note.contains("starts or ends with a space"))
    }

    @Test fun urduNetworkNameCountsBytes() {
        // 12 Arabic-script letters x 2 bytes = 24 bytes: allowed. 17 letters = 34 bytes: over the 32-byte SSID limit.
        code(mapOf("ssid" to "گھرکاوائیفائ"))
        assertThrows(InputError::class.java) { code(mapOf("ssid" to "ا".repeat(17))) }
    }

    @Test fun badInputIsRefused() {
        val short = assertThrows(InputError::class.java) { run(mapOf("password" to "1234567")) }
        assertTrue(short.message!!.contains("at least 8"))
        assertThrows(InputError::class.java) { run(mapOf("ssid" to "  ")) }
        assertThrows(InputError::class.java) { run(mapOf("password" to "x".repeat(64))) }
        assertThrows(InputError::class.java) { run(mapOf("password" to "pässwört123")) }
        assertThrows(InputError::class.java) { run(mapOf("security" to SECURITY[2], "password" to "123456")) }
        assertThrows(InputError::class.java) { run(mapOf("security" to SECURITY[3])) }
        assertThrows(InputError::class.java) { run(mapOf("password" to "")) }
    }
}
