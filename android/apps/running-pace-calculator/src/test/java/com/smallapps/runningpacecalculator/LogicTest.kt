package com.smallapps.runningpacecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun parse() { assertEquals(3723.0, parseTime("1:02:03", "t"), 0.0); assertEquals("1:02:03", hms(3723.0)); assertEquals("5:30", hms(330.0)) }
    @Test fun pace() { val s = buildSpec(); assertEquals("5:00", s.compute(mapOf("find" to "Pace", "dist" to "10", "time" to "50:00", "pace" to "")).items[0].second) }
    @Test fun dist() { val s = buildSpec(); assertEquals("10.00 km", s.compute(mapOf("find" to "Distance", "dist" to "", "time" to "1:00:00", "pace" to "6:00")).items[3].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseTime("5:75", "pace") } }
}
