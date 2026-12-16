package com.smallapps.bodymeasurementslog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Waist 88 -> 83, hips 104 -> 101.5, ratio 83 / 101.5 = 0.818; chest 96 -> 94.
        val o = spec.compute(spec.defaults())
        assertEquals("-5 cm", o.items[0].second); assertEquals("-2.5 cm", o.items[1].second); assertEquals("0.82 (below 0.85)", o.items[2].second)
        assertTrue(o.items[3].second.contains("increased risk")); assertEquals("Chest change" to "-2 cm", o.items[4])
    }
    @Test fun inches() {
        // 34 in = 86.36 cm.
        val o = spec.compute(spec.defaults() + ("unit" to "inches") + ("log" to "2026-01-01, 34, 40"))
        assertEquals("34 inches (86.4 cm, increased risk (above 80 cm))", o.items[3].second); assertEquals("0 inches", o.items[0].second); assertEquals(4, o.items.size)
    }
    @Test fun man() {
        val o = spec.compute(mapOf("unit" to "cm", "sex" to "Man", "log" to "2026-01-01, 104, 110"))
        assertEquals("0.95 (at or above 0.90)", o.items[2].second); assertTrue(o.items[3].second.contains("high risk"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-01-01, 80")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-01-01, 80, 0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "")) }
    }
}
