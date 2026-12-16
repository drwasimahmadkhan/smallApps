package com.smallapps.creditcardduetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() {
        val o = run(); assertEquals("107,000 of 300,000", o.items[0].second); assertEquals("36%", o.items[1].second)
        assertEquals("Visa gold, Monday, 28 December 2026", o.items[2].second); assertEquals("2027-01-05", o.rows[1][1]); assertEquals("3,100", o.rows[1][5])
        assertTrue(o.note.startsWith("Mastercard above 30%"))
    }
    @Test fun shortMonth() = assertEquals("2027-02-28", nextDue(31, java.time.LocalDate.parse("2027-02-10")).toString())
    @Test fun bad() { assertThrows(InputError::class.java) { parseCards("Visa, 100, 10, 32") } }
}
