package com.smallapps.statisticscalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun basic() {
        val s = stats(listOf(2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0))
        assertEquals(5.0, s.mean, 1e-12); assertEquals(4.5, s.median, 1e-12); assertEquals(listOf(4.0), s.modes)
        assertEquals(2.0, s.popSd, 1e-12); assertEquals(Math.sqrt(32.0 / 7), s.sampleSd, 1e-12)
    }
    @Test fun single() { val s = stats(listOf(3.0)); assertTrue(s.sampleSd.isNaN()); assertEquals(3.0, s.median, 0.0) }
    @Test fun parse() { assertEquals(listOf(1.0, -2.5, 3.0), parseNumbers("1, -2.5\n3")); assertThrows(InputError::class.java) { parseNumbers("1 two") } }
}
