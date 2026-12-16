package com.smallapps.sleeptimerandlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("7 h 6 min", o.items[0].second); assertEquals("Short by 0 h 24 min", o.items[1].second); assertEquals("23:00", o.items[2].second); assertEquals("1 h 55 min", o.items[3].second)
    }
    @Test fun crossMidnight() = assertEquals(450, Night("x", 23 * 60 + 30, 7 * 60).minutes)
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("log" to "Mon 11pm 7am")) } }
}
