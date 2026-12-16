package com.smallapps.creditcardduetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() {
        // Used 45,000 + 62,000 = 107,000 of 300,000 = 35.7%; Mastercard minimum 5% of 62,000 = 3,100; available 155,000 + 38,000.
        val o = run(); assertEquals("107,000 of 300,000", o.items[0].second); assertEquals("36%", o.items[1].second)
        assertEquals("Visa gold, Monday, 28 December 2026", o.items[2].second); assertEquals("2027-01-05", o.rows[1][1]); assertEquals("3,100", o.rows[1][5])
        assertEquals("193,000", o.items[4].second); assertEquals("5,350", o.items[5].second); assertTrue(o.note.startsWith("Mastercard above 30%"))
    }
    @Test fun shortMonth() { assertEquals("2027-02-28", nextDue(31, LocalDate.parse("2027-02-10")).toString()); assertEquals("2026-12-16", nextDue(16, LocalDate.parse("2026-12-16")).toString()) }
    @Test fun customMinimum() { assertEquals("1,000", run(mapOf("cards" to "Card, 50000, 10000, 1, 10")).rows[0][5]) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseCards("Visa, 100, 10, 32") }
        assertThrows(InputError::class.java) { parseCards("Visa, 0, 10, 5") }
        assertThrows(InputError::class.java) { parseCards("") }
    }
}
