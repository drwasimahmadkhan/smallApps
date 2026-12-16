package com.smallapps.timezonehelper

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun londonWinter() { val s = buildSpec(); val o = s.compute(mapOf("home" to "Karachi / Lahore", "when" to "2026-01-15 14:00")); val r = o.rows.first { it[0] == "London" }; assertEquals("Thu 15 Jan, 9:00 AM", r[1]); assertEquals("-5:00", r[2]) }
    @Test fun dst() { val s = buildSpec(); val r = s.compute(mapOf("home" to "Karachi / Lahore", "when" to "2026-07-15 14:00")).rows.first { it[0] == "London" }; assertEquals("-4:00", r[2]) }
    @Test fun halfHour() { val s = buildSpec(); val r = s.compute(mapOf("home" to "Karachi / Lahore", "when" to "2026-07-15 14:00")).rows.first { it[0].startsWith("Delhi") }; assertEquals("+0:30", r[2]) }
    @Test fun bad() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(mapOf("home" to "Dubai", "when" to "tomorrow")) } }
}
