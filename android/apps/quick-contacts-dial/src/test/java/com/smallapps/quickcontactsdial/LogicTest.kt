package com.smallapps.quickcontactsdial

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun defaults() {
        val o = run()
        assertEquals("Ammi" to "0300 1234567", o.items[0])
        assertEquals("+92 300 1234567", o.items[1].second)
        assertEquals("https://wa.me/923001234567", o.items[2].second)
        assertEquals("5 saved + 5 emergency, groups: Family, Health, Home, Emergency", o.items[3].second)
        assertEquals("None", o.items[4].second)
        assertEquals("03001234567", o.text)
        assertEquals(listOf("6", "Police", "Emergency", "15", "Short code"), o.rows[5])
        assertEquals(10, o.rows.size)
    }

    @Test fun formats() {
        // The same mobile written five ways is the same number.
        listOf("03001234567", "0300-1234567", "+92 300 1234567", "0092 300 1234567", "923001234567").forEach {
            assertEquals("0300 1234567", normalize(it, "x").dial)
        }
        val land = normalize("051-2345678", "x")
        assertEquals("Landline", land.kind); assertEquals("+92 512345678", land.intl)
        val uae = normalize("+971 50 123 4567", "x")
        assertEquals("+971501234567", uae.dial); assertEquals("971501234567", uae.wa)
        assertEquals("111 786 786", normalize("111-786-786", "x").dial)
        assertNull(normalize("1122", "x").wa)
    }

    @Test fun groupPickAndDuplicates() {
        val o = run(mapOf("contacts" to "Ammi, 0300 1234567, Family\nAmmi new phone, +923001234567, family\nOffice, 042 35761234, Work", "emergency" to "false", "group" to "FAMILY", "pick" to "3"))
        assertEquals("Office" to "04235761234", o.items[0])
        assertEquals("#2 Ammi new phone = #1", o.items[4].second)
        assertEquals(2, o.rows.size); assertEquals("Same number as #1", o.rows[1][4])
        // Only the emergency list.
        assertEquals("Police" to "15", run(mapOf("contacts" to "")).items[0])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { normalize("0300 12345", "x") }
        assertThrows(InputError::class.java) { normalize("call me", "x") }
        assertThrows(InputError::class.java) { normalize("+1 23", "x") }
        val e = assertThrows(InputError::class.java) { parseContacts("Ammi 03001234567") }
        assertTrue(e.message!!.contains("Line 1"))
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "", "emergency" to "false")) }
        assertThrows(InputError::class.java) { run(mapOf("pick" to "11")) }
        assertThrows(InputError::class.java) { run(mapOf("group" to "Cricket")) }
    }
}
