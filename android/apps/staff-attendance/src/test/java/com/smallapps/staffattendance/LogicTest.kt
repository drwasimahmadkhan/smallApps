package com.smallapps.staffattendance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun defaults() {
        // Imran 12 P of 13 working days = 92%; Shazia 12 P + 1 H = 12.5; Akbar 8 P, 3 A, 2 L = 62%; overall 45.5 / 52 = 87.5%
        val o = s.compute(s.defaults())
        assertEquals(listOf("Imran", "12", "1", "0", "92%", "OK"), o.rows[0]); assertEquals("12.5", o.rows[1][1])
        assertEquals(listOf("Akbar", "8", "3", "2", "62%", "Check"), o.rows[2])
        assertEquals("87.5%", o.items[0].second); assertEquals("4", o.items[1].second); assertEquals("2", o.items[2].second); assertEquals("Akbar", o.items[3].second)
    }
    @Test fun wages() {
        // At 1,000 a day with paid leave: 12,000 + 12,500 + 10,000 + 13,000 = 47,500; unpaid leave takes 2,000 off Akbar
        val o = s.compute(s.defaults() + ("wage" to "1000"))
        assertEquals("12,500", o.rows[1][6]); assertEquals("10,000", o.rows[2][6]); assertEquals("47,500", o.items[4].second)
        assertEquals("45,500", s.compute(s.defaults() + ("wage" to "1000") + ("leavePaid" to "false")).items[4].second)
    }
    @Test fun allOff() { val o = s.compute(s.defaults() + ("list" to "Ali: OOO")); assertEquals("100.0%", o.items[0].second); assertEquals("Nobody", o.items[3].second) }
    @Test fun parse() { assertEquals(listOf("Ali" to "PAH"), parseAttendance("Ali: p a h")) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseAttendance("Ali: PPX") }
        assertThrows(InputError::class.java) { parseAttendance("PPP") }
        assertThrows(InputError::class.java) { parseAttendance("Ali: " + "P".repeat(32)) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("wage" to "abc")) }
    }
}
