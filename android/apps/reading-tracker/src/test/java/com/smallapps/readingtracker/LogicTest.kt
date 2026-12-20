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

    @Test fun goalDayAndNearlyDone() {
        // Finish by today with 170 pages left: they all have to be read today, not "Date passed".
        assertEquals("All 170 pages today", run(mapOf("goal" to "2026-12-16")).items[3].second)
        // 319 of 320 is 99.7%, shown as 99% so an unfinished book never reads 100%; one page is left.
        val o = run(mapOf("log" to "319"))
        assertEquals("319 of 320 pages (99%)", o.items[0].second); assertEquals("1 page a day", o.items[3].second)
    }
    @Test fun datedLinesAreChecked() {
        // "2026-12-17 10" is tomorrow (today is 16 Dec); "2026-11-30: 10" is before the 1 Dec start.
        val future = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-01: 20\n\n2026-12-17 10")) }
        assertEquals("The date on line 3 is after today.", future.message)
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-11-30: 10")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-01: 20: 5")) }
        // A space works in place of the colon, and grouped numbers are read whole: 1,200 pages caps at the book's 320.
        val o = run(mapOf("log" to "2026-12-02 1,200"))
        assertEquals("Finished", o.items[2].second); assertTrue(o.note.startsWith("You logged 1200 pages"))
    }
}
