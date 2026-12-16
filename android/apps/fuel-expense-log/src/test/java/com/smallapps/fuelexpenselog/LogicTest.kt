package com.smallapps.fuelexpenselog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("13.3 km/L", o.items[0].second); assertEquals("810 km", o.items[1].second); assertEquals("13.4 km/L", o.items[2].second)
        assertEquals("24,112.00", o.items[3].second); assertEquals("20.06", o.items[4].second)
    }
    @Test fun noPrices() { val o = buildSpec().compute(mapOf("fills" to "2026-01-01, 100, 10\n2026-01-05, 300, 20")); assertEquals("10.0 km/L", o.items[0].second); assertEquals(4, o.items.size) }
    @Test fun sameOdo() { assertThrows(InputError::class.java) { parseFills("2026-01-01, 100, 10\n2026-01-02, 100, 5") } }
}
