package com.smallapps.examcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2027-02-20") + m) }
    @Test fun next() {
        // 20 Feb -> 2 Mar = 10 days, 30 h / 10 = 3.0 a day; all 95 h before 9 Mar (17 days) = 5.6 a day.
        // Fits at 6 h a day: 30 <= 60, 55 <= 78, 95 <= 102.
        val o = run()
        assertEquals("Physics in 10 days", o.items[0].second); assertEquals("3.0", o.rows[0][3]); assertEquals("5.6", o.items[1].second); assertTrue(o.items[2].second.startsWith("Yes"))
        assertEquals(listOf("Maths", "2027-03-09", "17 days", "2.4"), o.rows[2])
    }
    @Test fun tooTight() { assertEquals("No: not enough time before Physics", run(mapOf("avail" to "2")).items[2].second); assertEquals("No: not enough time before Maths", run(mapOf("avail" to "5.5")).items[2].second) }
    @Test fun sorted() { val e = parseExams("B, 2027-05-01\nA, 2027-04-01, 3"); assertEquals("A", e[0].name); assertEquals(0.0, e[1].hours, 0.0) }
    @Test fun past() { val o = run(mapOf("today" to "2027-03-05")); assertEquals("Done", o.rows[0][2]); assertEquals("Today", o.rows[1][2]); assertEquals("Maths in 4 days", o.items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseExams("Maths 2027-01-01") }
        assertThrows(InputError::class.java) { parseExams("Maths, 2027-01-01, -3") }
        assertThrows(InputError::class.java) { run(mapOf("avail" to "25")) }
    }
}
