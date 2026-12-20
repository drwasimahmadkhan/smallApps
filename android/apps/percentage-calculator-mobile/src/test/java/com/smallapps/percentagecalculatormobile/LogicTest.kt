package com.smallapps.percentagecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(mode: Int, a: String, b: String) = spec.compute(mapOf("mode" to MODES[mode], "a" to a, "b" to b))
    @Test fun modes() {
        assertEquals(30.0, percent(MODES[0], 15.0, 200.0), 1e-9); assertEquals(15.0, percent(MODES[1], 30.0, 200.0), 1e-9)
        assertEquals(25.0, percent(MODES[2], 80.0, 100.0), 1e-9); assertEquals(117.0, percent(MODES[3], 100.0, 17.0), 1e-9)
        assertEquals(150.0, percent(MODES[4], 200.0, 25.0), 1e-9); assertEquals(-50.0, percent(MODES[2], -10.0, -15.0), 1e-9)
        // 1,170 including 17% sales tax was 1,170 / 1.17 = 1,000 before tax.
        assertEquals(1000.0, percent(MODES[5], 1170.0, 17.0), 1e-9)
    }
    @Test fun defaults() {
        // 15% of 2,400 = 360.
        val o = spec.compute(spec.defaults()); assertEquals("360", o.items[0].second); assertEquals("15% of 2,400 is 360", o.items[1].second); assertEquals(3, o.items.size)
    }
    @Test fun change() {
        val o = run(2, "250", "200"); assertEquals("-20%", o.items[0].second); assertEquals("From 250 to 200 is a fall of 20%", o.items[1].second); assertEquals("-50", o.items[3].second)
        assertEquals("From 80 to 80 is no change", run(2, "80", "80").items[1].second)
    }
    @Test fun taxParts() {
        // 2,000 plus 17% = 2,340, of which the 17% part is 340; a 25% discount on 2,000 takes off 500.
        val add = run(3, "2000", "17"); assertEquals("2,340", add.items[0].second); assertEquals("The 17% part" to "340", add.items[3])
        assertEquals("1,500", run(4, "2000", "25").items[0].second)
        val back = run(5, "1170", "17"); assertEquals("1,000", back.items[0].second); assertEquals("1,000 plus 17% is 1,170", back.items[1].second); assertEquals("170", back.items[3].second)
    }
    @Test fun zero() {
        assertThrows(InputError::class.java) { percent(MODES[1], 1.0, 0.0) }
        assertThrows(InputError::class.java) { percent(MODES[2], 0.0, 5.0) }
        assertThrows(InputError::class.java) { percent(MODES[5], 100.0, -100.0) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("a" to "1e300")) }
        assertTrue(assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("b" to "12%")) }.message!!.contains("valid number"))
    }
}
