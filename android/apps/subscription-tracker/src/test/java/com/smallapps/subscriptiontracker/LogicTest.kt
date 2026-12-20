package com.smallapps.subscriptiontracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun totals() {
        // 1,100 + 479 + 6,500/12 + 15,000/3 = 7,120.67 a month, 85,448 a year.
        val o = run(); assertEquals("7,120.67", o.items[0].second); assertEquals("85,448.00", o.items[1].second)
        assertEquals("YouTube Premium", o.rows[0][0]); assertEquals("2027-01-02", o.rows[0][1]); assertEquals("17", o.rows[0][2])
    }
    @Test fun soon() { assertEquals("YouTube Premium, Gym", run(mapOf("soon" to "20")).items[3].second); assertEquals("None", run(mapOf("soon" to "0")).items[3].second)
        // On 14 Jan 2027 Netflix (from 14 Mar, monthly) renews that very day.
        assertEquals("Renewing today" to "Netflix", run(mapOf("soon" to "0", "today" to "2027-01-14")).items[3]) }
    @Test fun monthEnd() {
        val s = Sub("x", 1.0, 1, LocalDate.parse("2026-01-31"))
        assertEquals("2026-03-31", nextRenewal(s, LocalDate.parse("2026-03-01")).toString()); assertEquals("2026-01-31", nextRenewal(s, LocalDate.parse("2025-06-01")).toString())
    }
    @Test fun badCycle() {
        assertThrows(InputError::class.java) { parseSubs("A, 1, weekly, 2026-01-01") }
        assertThrows(InputError::class.java) { parseSubs("A, -1, monthly, 2026-01-01") }
        assertThrows(InputError::class.java) { run(mapOf("soon" to "100")) }
    }

    @Test fun groupedPriceIsRead() {
        assertEquals(12000.0, parseSubs("Internet, 12,000, yearly, 2026-03-01")[0].price, 0.0)
    }
}
