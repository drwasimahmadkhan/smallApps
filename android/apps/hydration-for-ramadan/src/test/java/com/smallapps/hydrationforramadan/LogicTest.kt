package com.smallapps.hydrationforramadan

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("10", o.items[0].second)
        // awake: 17:30-23:30 (360) + 04:15-05:15 (60) = 420 min; glass k at (k+0.5)*42
        assertEquals("17:51", o.items[1].second)
        assertEquals(10, o.rows.size)
        assertEquals("04:54", o.items[2].second)
    }
    @Test fun noSleepWindow() = assertEquals(listOf(18 * 60 + 60, 18 * 60 + 180), plan(18 * 60, 22 * 60, 23 * 60, 3 * 60, 2))
    @Test fun badTime() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("iftar" to "25:00")) } }
    @Test fun sameTime() { assertThrows(InputError::class.java) { plan(300, 300, 0, 0, 2) } }
}
