package com.smallapps.sleeptimerandlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Nights of 430, 375, 455, 350 and 520 minutes average 426 = 7 h 6 min; 06:45 minus 7.5 h minus 15 min = 23:00.
        val o = spec.compute(spec.defaults())
        assertEquals("7 h 6 min", o.items[0].second); assertEquals("Short by 0 h 24 min", o.items[1].second); assertEquals("23:00", o.items[2].second); assertEquals("1 h 55 min", o.items[3].second)
        assertEquals(listOf("Tue", "6 h 15 min"), o.rows[1])
    }
    @Test fun crossMidnight() { assertEquals(450, Night("x", 23 * 60 + 30, 7 * 60).minutes); assertEquals(90, Night("nap", 13 * 60, 14 * 60 + 30).minutes) }
    @Test fun rounding() { assertEquals("1 h 0 min", hm(59.6)); assertEquals("On target", spec.compute(spec.defaults() + ("goal" to "7")).items[1].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "Mon 11pm 7am")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "Mon 23:00 23:00")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goal" to "2")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("wake" to "25:00")) }
    }
}
