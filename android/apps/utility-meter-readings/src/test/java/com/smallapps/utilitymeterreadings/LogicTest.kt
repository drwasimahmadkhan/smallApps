package com.smallapps.utilitymeterreadings

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("143 units", o.items[0].second); assertEquals("7.5", o.items[1].second); assertEquals("226 units", o.items[3].second); assertEquals(3, o.rows.size)
    }
    @Test fun cost() { val o = buildSpec().compute(buildSpec().defaults() + ("price" to "50")); assertEquals("11,289.47", o.items[4].second) }
    @Test fun decreasing() { assertThrows(InputError::class.java) { parseReadings("2026-01-01 100\n2026-02-01 90") } }
    @Test fun one() { assertThrows(InputError::class.java) { parseReadings("2026-01-01 100") } }
}
