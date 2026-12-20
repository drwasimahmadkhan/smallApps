package com.smallapps.familycontactscard

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun phoneForms() {
        // All three ways of writing the same mobile end up as 0300-1234567 / +92 300 1234567.
        for (raw in listOf("0300-1234567", "+92 300 1234567", "0092 300 1234567", "923001234567", "+92 0300 1234567")) {
            val p = readPhone(raw, "x")
            assertEquals("0300-1234567", p.local); assertEquals("+92 300 1234567", p.international)
        }
        assertEquals(Phone("021-34567890", "+92 21 34567890", "Landline"), readPhone("(021) 3456 7890", "x"))
        assertEquals(Phone("0544-123456", "+92 544 123456", "Landline"), readPhone("0544 123456", "x"))
        assertEquals("Short code", readPhone("1122", "x").kind)
        assertEquals("+447700900123", readPhone("+44 7700 900123", "x").local)
    }

    @Test fun defaults() {
        val o = run()
        assertEquals("Tariq Khan (Father), 0300-1234567", o.items[0].second)
        assertEquals("5 (3 mobile, 2 landline)", o.items[1].second)
        assertEquals("None", o.items[2].second)
        assertEquals(listOf("3", "Dr. Imran Ali", "Family doctor", "051-2345678", "+92 51 2345678"), o.rows[2])
        assertEquals(listOf("4", "Bilal Khan", "Brother", "0333-5550001", "+92 333 5550001"), o.rows[3])
        val card = o.text!!
        assertTrue(card.startsWith("IN CASE OF EMERGENCY\nName: Ayesha Khan\nBlood group: B+"))
        assertTrue(card.contains("1. Tariq Khan (Father): 0300-1234567 - has the car"))
        assertTrue(card.endsWith("Helplines: Rescue 1122, Police 15, Edhi ambulance 115, Fire brigade 16"))
    }

    @Test fun duplicatesAndBackup() {
        val o = run(mapOf("list" to "Ali, Husband, 0300-1112223\nAli office, Work, +923001112223", "helplines" to "false", "medical" to ""))
        assertEquals("0300-1112223 (Ali and Ali office)", o.items[2].second)
        assertTrue(o.items[3].second.startsWith("Yes")) // both lines are the same phone, so no real backup
        assertTrue(!o.text!!.contains("Helplines") && !o.text!!.contains("Medical"))
        assertTrue(run().items[3].second.startsWith("No"))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { readPhone("0300-12345", "Line 2") }
        assertTrue(e.message!!.contains("11 digits"))
        assertThrows(InputError::class.java) { readPhone("call me", "Line 1") }
        assertThrows(InputError::class.java) { readPhone("+44 12", "Line 1") }
        assertThrows(InputError::class.java) { readPhone("3001234567", "Line 1") }
        assertThrows(InputError::class.java) { parseContacts("Tariq Khan, 0300-1234567") }
        assertThrows(InputError::class.java) { run(mapOf("list" to "  ")) }
        assertThrows(InputError::class.java) { run(mapOf("owner" to " ")) }
    }
}
