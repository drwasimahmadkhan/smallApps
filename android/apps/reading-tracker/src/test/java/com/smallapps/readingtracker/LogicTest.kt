package com.smallapps.readingtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun progress() {
        // 20 + 35 + 40 + 25 + 30 = 150 pages in 16 days = 9.375 a day; 170 left = 19 days -> 4 Jan; by 31 Dec: 170 / 15 = 11.3 -> 12.
        val o = run()
        assertEquals("150 of 320 pages (47%)", o.items[0].second); assertEquals("9.4 pages a day", o.items[1].second); assertEquals("Monday, 4 January 2027", o.items[2].second); assertEquals("12 pages a day", o.items[3].second)
        assertEquals("Atomic Habits: █████████░░░░░░░░░░░", o.text)
    }
    @Test fun plainNumbers() { val o = run(mapOf("log" to "200\n150")); assertEquals("Finished", o.items[2].second); assertEquals(3, o.items.size) }
    @Test fun notStarted() { assertEquals("Start reading to see", run(mapOf("log" to "")).items[2].second); assertEquals("Date passed", run(mapOf("goal" to "2026-12-10")).items[3].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("log" to "lots")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "yesterday: 20")) }
        assertThrows(InputError::class.java) { run(mapOf("today" to "2026-11-01")) }
    }
}
