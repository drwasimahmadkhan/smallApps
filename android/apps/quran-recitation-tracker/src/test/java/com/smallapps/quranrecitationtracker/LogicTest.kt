package com.smallapps.quranrecitationtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Pages 1-162 read without gaps: 162 / 604 = 26.8%. Page 163 is in Juz 9 (Juz 9 starts at page 2 + 8 x 20 = 162).
        // Read today, so count from 17 Dec to 15 Jan = 30 days: 442 / 30 = 14.7 -> 15 a day.
        // Last 7 days (10-16 Dec): 10 + 15 + 10 + 15 + 10 + 12 = 72 pages = 10.3 a day; 442 / 10.29 = 43 days -> 28 Jan 2027.
        val o = run()
        assertEquals("162 of 604 pages (26.8%)", o.items[0].second)
        assertEquals("Page 163, Juz 9", o.items[1].second)
        assertEquals("442 pages in 30 days from 2026-12-17: 15 pages a day", o.items[2].second)
        assertEquals("10.3 pages a day, done in about 43 days (2027-01-28)", o.items[3].second)
        assertEquals("12 pages", o.items[4].second)
        assertEquals("5 days", o.items[5].second)
        assertEquals("0", o.items[6].second)
        assertEquals(7, o.items.size)
        assertEquals(listOf("2026-12-01", "20", "1-20", "1", "3.3%"), o.rows[0])
        assertEquals(listOf("2026-12-16", "12", "151-162", "9", "26.8%"), o.rows.last())
    }

    @Test fun juzPages() {
        assertEquals(1, juz(21, 604)); assertEquals(2, juz(22, 604)); assertEquals(29, juz(581, 604)); assertEquals(30, juz(582, 604)); assertEquals(30, juz(604, 604))
        assertEquals(15, juz(300, 600))
    }

    @Test fun khatams() {
        // A 30-page booklet: 1-20 then 21-30 finishes a khatam; 1-5 starts the next round (5 / 30 = 16.7%).
        val o = run(mapOf("total" to "30", "log" to "2026-12-14, 1-20\n2026-12-15, 21-30\n2026-12-16, 1-5"))
        assertEquals("5 of 30 pages (16.7%)", o.items[0].second); assertEquals("1", o.items[6].second)
        assertEquals("Page 6, about Juz 6", o.items[1].second)
        assertEquals(listOf("66.7%", "100.0%", "16.7%"), o.rows.map { it[4] })
        val done = run(mapOf("total" to "30", "log" to "2026-12-16, 1-30"))
        assertEquals("1", done.items[6].second); assertEquals("Nothing left", done.items[2].second); assertEquals("Done", done.items[3].second)
        assertEquals("Page 1, for a new khatam", done.items[1].second)
    }

    @Test fun gapsAndLateTarget() {
        // 1-60, 66-70 and 72-80 = 60 + 5 + 9 = 74 pages; 61-65 and 71 skipped. Nothing read in the last week on 30 Dec.
        val o = run(mapOf("log" to "2026-12-10, 1-60\n2026-12-11, 66-70\n2026-12-12, 72-80", "target" to "2026-12-01", "today" to "2026-12-30"))
        assertEquals("74 of 604 pages (12.3%)", o.items[0].second)
        assertEquals("61-65, 71", o.items[7].second)
        assertEquals("The date has passed: 530 pages left", o.items[2].second)
        assertEquals("Today is the last day: 442 pages left", run(mapOf("target" to "2026-12-16")).items[2].second)
        assertEquals("No reading in the last 7 days", o.items[3].second); assertEquals("0 days", o.items[5].second); assertEquals("Not yet", o.items[4].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseLog("2026-12-17, 1-5", 604, today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-10, 600-605", 604, today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-10, 50-40", 604, today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-10 1-20", 604, today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-10, one-two", 604, today) }
        assertThrows(InputError::class.java) { run(mapOf("total" to "10")) }
    }
}
