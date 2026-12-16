package com.smallapps.petrolcostsplitter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun withDriver() { val s = split(120.0, 12.0, 250.0, 100.0, 3, true); assertEquals(10.0, s.litres, 1e-9); assertEquals(650.0, s.each, 1e-9); assertEquals(2600.0, s.total, 1e-9) }
    @Test fun passengersOnly() { assertEquals(1300.0, split(120.0, 12.0, 250.0, 100.0, 2, false).each, 1e-9) }
    @Test fun defaults() {
        // 60 km / 12 = 5 L x 265 = 1,325 shared by 4 = 331.25; round trip doubles it.
        val o = spec.compute(spec.defaults())
        assertEquals("331.25", o.items[0].second); assertEquals("1,325.00", o.items[1].second); assertEquals("5.00 litres", o.items[2].second); assertEquals("22.08", o.items[4].second)
        assertEquals("662.50", spec.compute(spec.defaults() + ("round" to "true")).items[0].second)
    }
    @Test fun nobody() {
        assertThrows(InputError::class.java) { split(1.0, 1.0, 1.0, 0.0, 0, false) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("avg" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("riders" to "1.5")) }
    }
}
