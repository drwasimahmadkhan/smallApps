package com.smallapps.readingtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun progress() { val o = run(); assertEquals("150 of 320 pages (47%)", o.items[0].second); assertEquals("9.4 pages a day", o.items[1].second); assertEquals("Monday, 4 January 2027", o.items[2].second); assertEquals("12 pages a day", o.items[3].second) }
    @Test fun plainNumbers() { assertEquals("Finished", run(mapOf("log" to "200\n150")).items[2].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { run(mapOf("log" to "lots")) } }
}
