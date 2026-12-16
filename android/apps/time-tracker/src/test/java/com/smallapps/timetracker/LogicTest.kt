package com.smallapps.timetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        // Website 150 + 165 = 315 min, emails 40 + 25 = 65, logo 80: 460 min = 7 h 40; earned 5.25 x 3,000 + 80/60 x 2,500 = 19,083.
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("7 h 40 min", o.items[0].second); assertEquals("6 h 35 min (86%)", o.items[1].second); assertEquals("19,083", o.items[2].second); assertEquals("2,899", o.items[3].second)
        assertEquals(listOf("Client website", "5 h 15 min", "68%", "15,750"), o.rows[0]); assertEquals("—", o.rows[2][3])
    }
    @Test fun midnight() { assertEquals(90L, parseBlocks("Night, 23:30-01:00")[0].minutes); assertEquals(15L, parseBlocks("A, b, 10:00-10:15")[0].minutes); assertEquals(1440L, parseBlocks("Shift, 00:00-24:00")[0].minutes) }
    @Test fun noRates() { val o = buildSpec().compute(mapOf("list" to "Study, 08:00-09:00", "rates" to "")); assertEquals("0 h 0 min (0%)", o.items[1].second); assertEquals("—", o.items[3].second) }
    @Test fun rateCommasAndTypos() {
        // "3,000" used to be read as a rate of 0 for a project called "Client website, 3". 2 h at 3,000 = 6,000.
        val o = buildSpec().compute(mapOf("list" to "Client website, 09:00-11:00\nLate, 23:00-24:00", "rates" to "Client website, 3,000\nLogo for Aly, 2500"))
        assertEquals("6,000", o.items[2].second); assertEquals("3 h 0 min", o.items[0].second)
        assertEquals("These rates match no project, so check the spelling: logo for aly.", o.note)
        assertEquals(mapOf("a, b" to 100.0), parseRates("A, b, 100"))
    }
    @Test fun roundUp() {
        // 09:00-09:40 = 40 min -> 45 at 15-minute steps; 10:00-10:15 stays 15. 60 min at 3,000 an hour = 3,000.
        val o = buildSpec().compute(mapOf("list" to "Web, 09:00-09:40\nWeb, 10:00-10:15", "rates" to "Web, 3000", "roundTo" to "15"))
        assertEquals("1 h 0 min", o.items[0].second); assertEquals("3,000", o.items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseRates("Web, 3,00") }
        assertThrows(InputError::class.java) { parseRates("Web, 300\nweb, 400") }
        assertThrows(InputError::class.java) { parseBlocks("Work, 24:00-02:00") }
        assertThrows(InputError::class.java) { parseBlocks("Work, 9-5") }
        assertThrows(InputError::class.java) { parseBlocks("Work, 09:00-09:00") }
        assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("rates" to "Client website, -5")) }
    }
}
