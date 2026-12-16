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
    @Test fun midnight() { assertEquals(90L, parseBlocks("Night, 23:30-01:00")[0].minutes); assertEquals(15L, parseBlocks("A, b, 10:00-10:15")[0].minutes) }
    @Test fun noRates() { val o = buildSpec().compute(mapOf("list" to "Study, 08:00-09:00", "rates" to "")); assertEquals("0 h 0 min (0%)", o.items[1].second); assertEquals("—", o.items[3].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBlocks("Work, 9-5") }
        assertThrows(InputError::class.java) { parseBlocks("Work, 09:00-09:00") }
        assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("rates" to "Client website, -5")) }
    }
}
