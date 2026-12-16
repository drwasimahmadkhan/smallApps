package com.smallapps.bloodsugardiary

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("120 mg/dL", o.items[0].second); assertEquals("67%", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("1", o.items[3].second)
        assertEquals(listOf("fasting", "3", "101", "98", "104"), o.rows[0])
    }
    @Test fun mmol() { val o = buildSpec().compute(mapOf("unit" to "mmol/L", "log" to "2026-12-01, 5.5, fasting", "low" to "70", "high" to "180")); assertEquals("5.5 mmol/L", o.items[0].second) }
    @Test fun badTag() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("log" to "2026-12-01, 100, lunch")) } }
}
