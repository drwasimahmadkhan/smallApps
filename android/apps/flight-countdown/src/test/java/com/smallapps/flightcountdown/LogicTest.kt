package com.smallapps.flightcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val base = mapOf("date" to "2026-12-20", "time" to "21:40", "early" to "3 (international)", "drive" to "45", "nowDate" to "2026-12-16", "nowTime" to "13:00")
    @Test fun countdown() {
        val o = buildSpec().compute(base)
        assertEquals("4 d 8 h 40 min", o.items[0].second); assertEquals("Sun 20 Dec, 17:55", o.items[1].second); assertEquals("4 d 4 h 55 min", o.items[2].second)
    }
    @Test fun late() { val o = buildSpec().compute(base + ("nowDate" to "2026-12-20") + ("nowTime" to "19:00")); assertEquals("Leave now", o.items[2].second); assertEquals("2 h 40 min", o.items[0].second) }
    @Test fun departed() { assertEquals("Departed", buildSpec().compute(base + ("nowDate" to "2026-12-21")).items[0].second) }
    @Test fun badTime() { assertThrows(InputError::class.java) { buildSpec().compute(base + ("time" to "9pm")) } }
}
