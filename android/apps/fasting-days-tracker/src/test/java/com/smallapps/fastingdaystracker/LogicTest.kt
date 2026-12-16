package com.smallapps.fastingdaystracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // 2026-12-14 is a Monday.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("from" to "2026-12-14") + m) }
    @Test fun monThu() { val o = run(); assertEquals("11 of 15", o.items[0].second); assertEquals("Monday, 18 January 2027", o.items[1].second) }
    @Test fun everyDay() { assertEquals("Thursday, 24 December 2026", run(mapOf("days" to "Every day")).items[1].second) }
    @Test fun allDone() { assertEquals("All made up", run(mapOf("done" to "20")).items[1].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { run(mapOf("missed" to "2025")) } }
}
