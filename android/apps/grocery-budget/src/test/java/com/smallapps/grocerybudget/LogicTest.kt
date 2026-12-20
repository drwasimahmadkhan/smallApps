package com.smallapps.grocerybudget

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("month" to "2026-12") + ("today" to "16") + m) }
    @Test fun defaults() {
        // 24500 + 1800 + 2600 + 1500 + 4800 + 2100 = 37,300; left 22,700 over 16 days (16..31) = 1,418.75;
        // pace 37,300 / 16 x 31 = 72,268.75; even spend by day 16 = 60,000 x 16 / 31 = 30,967.7
        val o = run()
        assertEquals("37,300 of 60,000 (62%)", o.items[0].second); assertEquals("Left" to "22,700", o.items[1]); assertEquals("1,419", o.items[2].second)
        assertEquals("72,269", o.items[3].second); assertEquals("30,968", o.items[4].second); assertEquals("Dec 1 monthly ration (24,500)", o.items[5].second)
        assertEquals(6, o.rows.size)
    }
    @Test fun over() { val o = run(mapOf("budget" to "30000")); assertEquals("Over budget", o.items[2].second); assertEquals("Over budget by" to "7,300", o.items[1]) }
    @Test fun lastDay() { assertEquals("22,700", run(mapOf("today" to "31")).items[2].second); assertEquals("37,300", run(mapOf("today" to "31")).items[3].second) }
    @Test fun empty() { val o = run(mapOf("spent" to "")); assertEquals("—", o.items[5].second); assertEquals("0", o.items[3].second) }
    @Test fun thousandsInAmount() {
        val o = run(mapOf("spent" to "meat, 1,500\nRent, 1,50,000"))
        assertEquals(listOf("meat", "1,500"), o.rows[0])
        assertEquals(listOf("Rent", "150,000"), o.rows[1])
        assertEquals("151,500 of 60,000 (253%)", o.items[0].second)
    }
    @Test fun quotedName() {
        val o = run(mapOf("spent" to "\"Meat, halal\", 1,500"))
        assertEquals(listOf("Meat, halal", "1,500"), o.rows[0])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("spent" to "vegetables 1800")) }
        assertThrows(InputError::class.java) { run(mapOf("today" to "32")) }
        assertThrows(InputError::class.java) { run(mapOf("month" to "2026-13")) }
        assertThrows(InputError::class.java) { run(mapOf("budget" to "0")) }
    }
}
