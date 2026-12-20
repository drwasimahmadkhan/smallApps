package com.smallapps.examcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2027-02-20") + m) }

    @Test fun next() {
        // Feb 2027 has 28 days: 20 Feb -> 2 Mar = 8 + 2 = 10 days, 30 h / 10 = 3.0 a day.
        // 5 Mar is 13 days away (25 / 13 = 1.92), 9 Mar is 17 days away (40 / 17 = 2.35).
        // All 95 h before 9 Mar = 95 / 17 = 5.59 a day. At 6 h a day: 30 <= 60, 55 <= 78, 95 <= 102, so it fits.
        val o = run()
        assertEquals("Physics in 10 days", o.items[0].second)
        assertEquals("95", o.items[1].second)
        assertEquals("5.6", o.items[2].second)
        assertEquals("Yes, with 6.0 h a day", o.items[3].second)
        assertEquals(listOf("Physics", "2027-03-02", "10 days", "3.0"), o.rows[0])
        assertEquals(listOf("Chemistry", "2027-03-05", "13 days", "1.9"), o.rows[1])
        assertEquals(listOf("Maths", "2027-03-09", "17 days", "2.4"), o.rows[2])
    }

    @Test fun tooTight() {
        // 2 h a day: Physics needs 30 h in 10 days = 20 h of room, 10 h short.
        assertEquals("No: 10.0 h short before Physics", run(mapOf("avail" to "2")).items[3].second)
        // 5.5 h a day: 30 <= 55, 55 <= 71.5, but 95 > 17 x 5.5 = 93.5, 1.5 h short before Maths.
        assertEquals("No: 1.5 h short before Maths", run(mapOf("avail" to "5.5")).items[3].second)
    }

    @Test fun sortedAndOptionalHours() {
        val e = parseExams("B, 2027-05-01\nA, 2027-04-01, 3")
        assertEquals("A", e[0].name); assertEquals(0.0, e[1].hours, 0.0)
        // A grouped figure stays one field.
        assertEquals(1000.0, parseExams("Thesis, 2027-06-01, 1,000")[0].hours, 0.0)
    }

    @Test fun examDayAndPast() {
        val o = run(mapOf("today" to "2027-03-05"))
        assertEquals("Done", o.rows[0][2]); assertEquals("Today", o.rows[1][2]); assertEquals("—", o.rows[1][3])
        assertEquals("Chemistry today", o.items[0].second)
        // 9 Mar is 4 days after 5 Mar; only Maths' 40 h are left: 40 / 4 = 10.0 a day, more than 6, so it does not fit.
        assertEquals("10.0", o.items[2].second); assertEquals("No: 16.0 h short before Maths", o.items[3].second)
        assertEquals("Maths in 1 day", run(mapOf("today" to "2027-03-08")).items[0].second)
        val after = run(mapOf("today" to "2027-04-01"))
        assertEquals("None ahead", after.items[0].second); assertEquals("0.0", after.items[2].second); assertTrue(after.items[3].second.startsWith("Yes"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseExams("Maths 2027-01-01") }
        assertThrows(InputError::class.java) { parseExams("Maths, 2027-01-01, -3") }
        assertThrows(InputError::class.java) { parseExams("Maths, 2027-02-30, 3") }
        assertThrows(InputError::class.java) { parseExams("Maths, 2027-03-01, 1,5") }
        assertThrows(InputError::class.java) { parseExams("") }
        val e = assertThrows(InputError::class.java) { run(mapOf("avail" to "25")) }
        assertEquals("Study hours per day must be at most 24.", e.message)
    }
}
