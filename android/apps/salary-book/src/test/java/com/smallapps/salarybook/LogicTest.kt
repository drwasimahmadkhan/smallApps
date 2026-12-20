package com.smallapps.salarybook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun defaults() {
        // Imran: 32,000/30 = 1,066.67 a day; 2 days = 2,133; 6 h overtime at 1,066.67/8 = 800; 32,000 - 2,133 + 800 - 5,000 = 25,667
        val o = s.compute(s.defaults())
        assertEquals(listOf("Imran", "32,000", "−2,133", "+800", "−5,000", "25,667"), o.rows[0])
        assertEquals(listOf("Shazia", "28,000", "0", "0", "0", "28,000"), o.rows[1])
        assertEquals(listOf("Akbar", "37,000", "−1,233", "+1,850", "−10,000", "27,617"), o.rows[2])
        assertEquals("21,667", o.rows[3][5]); assertEquals("102,951", o.items[0].second); assertEquals("15,000", o.items[1].second)
        assertEquals("122,000", o.items[3].second); assertEquals("6,699", o.items[4].second); assertEquals("2,650", o.items[5].second)
    }
    @Test fun overtimeRate() {
        // 24,000 over 30 days = 800 a day, 100 an hour; 10 h at 1.5x = 1,500
        val o = s.compute(s.defaults() + ("staff" to "Ali, 24000, 0, 0, 10") + ("ot" to "1.5")); assertEquals("+1,500", o.rows[0][3]); assertEquals("25,500", o.rows[0][5])
        assertEquals("+1,600", s.compute(s.defaults() + ("staff" to "Ali, 24000, 0, 0, 10") + ("ot" to "1.5") + ("days" to "30") + ("hours" to "7.5")).rows[0][3])
    }
    @Test fun advanceBig() { val o = s.compute(s.defaults() + ("staff" to "Ali, 10000, 0, 12000")); assertEquals("Advance not fully covered" to "Ali still owes 2,000", o.items[6]) }
    @Test fun decimalCommaFields() {
        val a = parseStaff("Ali, 30000, 0,5, 0")[0]
        assertEquals(0.0, a.absent, 0.0); assertEquals(0.5, a.advance, 0.0); assertEquals(0.0, a.overtime, 0.0)
        val b = parseStaff("Ali, 30000, 0, 1,50,000, 0")[0]
        assertEquals(150000.0, b.advance, 0.0)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseStaff("Ali") }
        assertThrows(InputError::class.java) { parseStaff("Ali, 1000, 40") }
        assertThrows(InputError::class.java) { parseStaff(", 1000") }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("days" to "15")) }
    }
}
