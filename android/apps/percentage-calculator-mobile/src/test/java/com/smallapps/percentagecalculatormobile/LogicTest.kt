package com.smallapps.percentagecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun modes() {
        assertEquals(30.0, percent(MODES[0], 15.0, 200.0), 1e-9); assertEquals(15.0, percent(MODES[1], 30.0, 200.0), 1e-9)
        assertEquals(25.0, percent(MODES[2], 80.0, 100.0), 1e-9); assertEquals(117.0, percent(MODES[3], 100.0, 17.0), 1e-9)
        assertEquals(150.0, percent(MODES[4], 200.0, 25.0), 1e-9); assertEquals(-50.0, percent(MODES[2], -10.0, -15.0), 1e-9)
    }
    @Test fun defaults() {
        // 15% of 2,400 = 360.
        val o = spec.compute(spec.defaults()); assertEquals("360", o.items[0].second); assertEquals("15% of 2,400 is 360", o.items[1].second)
    }
    @Test fun change() { val o = spec.compute(mapOf("mode" to MODES[2], "a" to "250", "b" to "200")); assertEquals("-20%", o.items[0].second); assertEquals("From 250 to 200 is a fall of 20%", o.items[1].second) }
    @Test fun zero() {
        assertThrows(InputError::class.java) { percent(MODES[1], 1.0, 0.0) }
        assertThrows(InputError::class.java) { percent(MODES[2], 0.0, 5.0) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("a" to "1e300")) }
    }
}
