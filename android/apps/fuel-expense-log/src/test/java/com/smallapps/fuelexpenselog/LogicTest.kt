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
        assertEquals("Total spent", o.items[3].first); assertEquals("Rs 24,112.00", o.items[3].second); assertEquals("Rs 20.06", o.items[4].second); assertEquals(listOf("2026-11-16", "420", "32", "13.1"), o.rows[0])
    }
    @Test fun noPrices() { val o = buildSpec().compute(mapOf("fills" to "2026-01-01, 100, 10\n2026-01-05, 300, 20")); assertEquals("10.0 km/L (10.0 L/100 km)", o.items[0].second); assertEquals(4, o.items.size) }
    @Test fun unsorted() { assertEquals(100.0, parseFills("2026-01-05, 300, 20\n2026-01-01, 100, 10")[0].odo, 0.0) }
    @Test fun todaysPriceAndMonth() {
        // 61 L per 810 km at Rs 268 = 268 x 61 / 810 = Rs 20.18 a km; 1,200 km a month = 1,200 x 61 / 810 = 90.4 L = Rs 24,219.
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("Rs 20.18", o.items[5].second)
        assertEquals("Fuel for 1,200 km a month", o.items[6].first); assertEquals("Rs 24,219 (90 L)", o.items[6].second)
        assertEquals(5, buildSpec().compute(buildSpec().defaults() + mapOf("price" to "", "monthly" to "")).items.size)
        assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("price" to "0")) }
    }

    @Test fun somePricesMissing() {
        // Spent counts only the priced fills: 30 x 262 + 29 x 268 = 7,860 + 7,772 = 15,632; cost per km is left out because the 16 Nov fill has no price.
        val o = buildSpec().compute(mapOf("fills" to "2026-11-02, 45200, 30, 262\n2026-11-16, 45620, 32\n2026-12-01, 46010, 29, 268"))
        assertEquals("Spent on fill-ups with a price", o.items[3].first); assertEquals("Rs 15,632.00", o.items[3].second); assertEquals(4, o.items.size)
    }

    @Test fun datesMustFollowOdometer() {
        val e = assertThrows(InputError::class.java) { parseFills("2026-12-01, 46010, 29\n2026-11-16, 46500, 32") }
        assertTrue(e.message!!.contains("Check the dates"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 10\n2026-01-02, 100, 5") }
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 10") }
        assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 0\n2026-01-02, 200, 5") }
    }

    @Test fun groupedOdometerIsRead() {
        val f = parseFills("2026-11-01, 45,200, 30\n2026-11-15, 45,650, 32, 265")
        assertEquals(45200.0, f[0].odo, 0.0); assertEquals(45650.0, f[1].odo, 0.0); assertEquals(265.0, f[1].price!!, 0.0)
    }
}
