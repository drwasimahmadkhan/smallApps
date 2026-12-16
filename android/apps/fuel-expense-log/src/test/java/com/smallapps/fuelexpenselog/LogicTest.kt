package com.smallapps.fuelexpenselog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        // 46,010 - 45,200 = 810 km on 32 + 29 = 61 L = 13.3 km/L (7.5 L/100 km); last leg 390 / 29 = 13.4.
        // Spent 30x262 + 32x265 + 29x268 = 24,112; cost per km (8,480 + 7,772) / 810 = 20.06.
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("13.3 km/L (7.5 L/100 km)", o.items[0].second); assertEquals("810 km", o.items[1].second); assertEquals("13.4 km/L", o.items[2].second)
        assertEquals("24,112.00", o.items[3].second); assertEquals("20.06", o.items[4].second); assertEquals(listOf("2026-11-16", "420", "32", "13.1"), o.rows[0])
    }
    @Test fun noPrices() { val o = buildSpec().compute(mapOf("fills" to "2026-01-01, 100, 10\n2026-01-05, 300, 20")); assertEquals("10.0 km/L (10.0 L/100 km)", o.items[0].second); assertEquals(4, o.items.size) }
    @Test fun unsorted() { assertEquals(100.0, parseFills("2026-01-05, 300, 20\n2026-01-01, 100, 10")[0].odo, 0.0) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 10\n2026-01-02, 100, 5") }
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 10") }
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 0\n2026-01-02, 200, 5") }
    }
}
