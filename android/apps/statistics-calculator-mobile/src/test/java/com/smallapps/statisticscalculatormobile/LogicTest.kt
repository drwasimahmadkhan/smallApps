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
        // QUARTILE.INC: position 1.75 -> 4, position 5.25 -> 5 + 0.25 * 2 = 5.5
        assertEquals(4.0, s.q1, 1e-12); assertEquals(5.5, s.q3, 1e-12)
    }
    @Test fun screen() {
        // 12 15 15 18 20 22 25: sum 127, mean 18.1429, sample SD 4.5251, population SD 4.1894, Q1 15, Q3 21.
        val sp = buildSpec(); val o = sp.compute(sp.defaults())
        assertEquals("18.1429", o.items[0].second); assertEquals("18", o.items[1].second); assertEquals("15", o.items[2].second)
        assertEquals("4.5251", o.items[3].second); assertEquals("4.1894", o.items[4].second); assertEquals("127", o.items[6].second)
        assertEquals("15 / 21", o.items[8].second); assertEquals("6", o.items[9].second)
        assertEquals(listOf("15", "2", "28.6%"), o.rows[1])
    }
    @Test fun single() {
        val s = stats(listOf(3.0)); assertTrue(s.sampleSd.isNaN()); assertEquals(3.0, s.median, 0.0); assertEquals(3.0, s.q3, 0.0)
        val sp = buildSpec(); assertEquals("Needs 2 or more numbers", sp.compute(mapOf("data" to "3", "dp" to "4")).items[3].second)
    }
    @Test fun twoModes() { assertEquals(listOf(1.0, 2.0), stats(listOf(2.0, 1.0, 2.0, 1.0, 3.0)).modes); assertEquals(emptyList<Double>(), stats(listOf(1.0, 2.0)).modes) }
    @Test fun groupedValuesStayWhole() {
        // "8,400 9,100 1,25,000" is three values (a plain split on commas made it five: 8, 400, 9, 100, ...).
        assertEquals(listOf(8400.0, 9100.0, 125000.0), parseNumbers("8,400 9,100\n1,25,000"))
        assertEquals(listOf(8400.0, 9100.0), parseNumbers("8,400, 9,100"))
        // With no spaces at all, commas separate the values.
        assertEquals(listOf(1.0, 2.0, 3.0), parseNumbers("1,2,3"))
        // A comma that is neither grouping nor followed by a space is refused, not guessed.
        val e = assertThrows(InputError::class.java) { parseNumbers("12,15 18") }
        assertTrue(e.message!!.contains("12,15"))
    }
    @Test fun compareValue() {
        // 12 15 15 18 20 22 25: 5 of 7 values are at or below 20 = 71.4%; z = (20 - 18.142857) / 4.525062 = 0.41.
        val sp = buildSpec(); val o = sp.compute(sp.defaults() + ("check" to "20"))
        assertEquals("71.4% of values are at or below it; z-score 0.41", o.items[10].second)
        assertEquals("18.14", sp.compute(sp.defaults() + ("dp" to "2")).items[0].second)
        assertEquals("all values are equal", sp.compute(mapOf("data" to "5 5", "check" to "5", "dp" to "2")).items[10].second.substringAfter("; ").substringBefore(", so"))
        assertThrows(InputError::class.java) { sp.compute(sp.defaults() + ("check" to "abc")) }
        assertThrows(InputError::class.java) { sp.compute(sp.defaults() + ("dp" to "11")) }
    }
    @Test fun parse() {
        assertEquals(listOf(1.0, -2.5, 3.0), parseNumbers("1, -2.5\n3"))
        assertThrows(InputError::class.java) { parseNumbers("1 two") }; assertThrows(InputError::class.java) { parseNumbers("   ") }
        assertThrows(InputError::class.java) { parseNumbers("1 NaN") }; assertThrows(InputError::class.java) { parseNumbers("1e300") }
    }
}
