package com.smallapps.bloodsugardiary

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // (104+162+98+188+66+101)/6 = 119.8; one low (66), one high (188); A1c = (119.8+46.7)/28.7 = 5.8.
        val o = spec.compute(spec.defaults())
        assertEquals("120 mg/dL", o.items[0].second); assertEquals("67%", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("1", o.items[3].second)
        assertEquals("5.8%", o.items[4].second); assertEquals(listOf("fasting", "3", "101", "98", "104"), o.rows[0])
    }
    @Test fun mmol() { val o = spec.compute(mapOf("unit" to "mmol/L", "log" to "2026-12-01, 5.5, fasting", "low" to "70", "high" to "180")); assertEquals("5.5 mmol/L", o.items[0].second) }
    @Test fun mmolLimits() {
        // 3.9 and 10 mmol/L limits = 70.2 and 180 mg/dL; 3.8 is low, 10.5 high, 6 in range.
        val o = spec.compute(mapOf("unit" to "mmol/L", "log" to "2026-12-01, 3.8, fasting\n2026-12-01, 10.5, after meal\n2026-12-02, 6", "low" to "3.9", "high" to "10"))
        assertEquals("6.8 mmol/L", o.items[0].second); assertEquals("33%", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("1", o.items[3].second)
    }
    @Test fun limitsAreInclusiveAndSpan() {
        // 70 and 180 sit exactly on the limits, so they count as in range; 69 is low. Mean (70+180+69)/3 = 106.3.
        val o = spec.compute(mapOf("unit" to "mg/dL", "log" to "2026-12-01, 70, fasting\n2026-12-05, 180, after meal\n2026-12-03, 69", "low" to "70", "high" to "180"))
        assertEquals("106 mg/dL", o.items[0].second); assertEquals("67%", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("0", o.items[3].second)
        assertEquals("3 over 5 days (2026-12-01 to 2026-12-05)", o.items[5].second)
        // Defaults: 10 to 13 Dec is 4 days.
        assertEquals("6 over 4 days (2026-12-10 to 2026-12-13)", spec.compute(spec.defaults()).items[5].second)
    }
    @Test fun badInput() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-12-01, 100, lunch")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("low" to "200")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-12-01, 5,5, fasting")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-12-01, 800, fasting")) }
    }
}
