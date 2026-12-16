package com.smallapps.heartratezones

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun tanaka() { assertEquals(180, maxHr(40.0)); assertEquals(184, maxHr(35.0)) }
    @Test fun karvonen() { assertEquals(Triple("Zone 2 – light (endurance)", 144, 158), zones(200, 60)[1]); assertEquals(120, zones(200, null)[1].second) }
    @Test fun table() {
        // Age 35: 208 - 24.5 = 183.5 -> 184; zone 1 is 50-60% = 92 to 110.
        val o = spec.compute(spec.defaults())
        assertEquals(5, o.rows.size); assertEquals(listOf("Zone 1 – very light (recovery)", "50-60%", "92", "110"), o.rows[0])
        // Karvonen with rest 60: 60 + 124 * 0.6 = 134, 60 + 124 * 0.7 = 147.
        assertEquals(listOf("134", "147"), spec.compute(spec.defaults() + ("rest" to "60")).rows[1].takeLast(2))
    }
    @Test fun ownMax() { assertEquals("190 bpm", spec.compute(spec.defaults() + ("max" to "190")).items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("rest" to "110", "max" to "105")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("age" to "abc")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rest" to "72.5")) }
    }
}
