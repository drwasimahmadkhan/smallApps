package com.smallapps.utilitymeterreadings

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        // Periods: 30 days 368 units (12.3/day), 31 days 263 (8.5/day), 19 days 143 (7.53/day).
        // 30 days at 7.526 = 225.8; overall 774 units over 80 days = 9.7/day; expected 11,004 + 225.8 = 11,230.
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("143 units", o.items[0].second); assertEquals("7.5 units", o.items[1].second); assertEquals("9.7 units", o.items[2].second); assertEquals("226 units", o.items[3].second)
        assertEquals("774 units over 80 days", o.items[4].second); assertEquals("Expected reading on 2026-12-20" to "11,230", o.items[5])
        assertEquals(3, o.rows.size); assertEquals(listOf("2026-09-01", "2026-10-01", "30", "368", "12.3"), o.rows[0])
    }
    @Test fun gasUnit() {
        // 2 hm³ over 10 days = 0.2 a day; the unit comes from the meter picked.
        val o = buildSpec().compute(mapOf("kind" to "Gas (hm³)", "r" to "2026-01-01 100\n2026-01-11 102", "price" to ""))
        assertEquals("2 hm³", o.items[0].second); assertEquals("0.2 hm³", o.items[1].second); assertEquals("6 hm³", o.items[3].second)
    }
    @Test fun cost() { val o = buildSpec().compute(buildSpec().defaults() + ("price" to "50")); assertEquals("11,289.47", o.items[6].second) }
    @Test fun unsorted() { val r = parseReadings("2026-02-01 150\n2026-01-01 100"); assertEquals(100.0, r[0].value, 0.0); assertEquals(2, r.size) }
    @Test fun decreasing() { assertThrows(InputError::class.java) { parseReadings("2026-01-01 100\n2026-02-01 90") }; assertThrows(InputError::class.java) { parseReadings("2026-01-01 100\n2026-01-01 120") } }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseReadings("2026-01-01 100") }
        assertThrows(InputError::class.java) { parseReadings("2026-01-01 100\n2026-13-01 120") }
        assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("price" to "abc")) }
    }

    @Test fun groupedReadingsAreRead() {
        // "12,345" used to split into 12 and 345, so the line was refused.
        val r = parseReadings("2026-11-01 12,345\n2026-12-01, 12,610\n2026-10-01 9,800")
        assertEquals(listOf(9800.0, 12345.0, 12610.0), r.map { it.value })
        assertEquals(listOf(112000.0, 112450.0), parseReadings("2026-01-01 1,12,000\n2026-02-01,1,12,450").map { it.value })
    }
}
