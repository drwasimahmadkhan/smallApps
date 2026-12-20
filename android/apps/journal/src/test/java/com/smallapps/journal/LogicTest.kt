package com.smallapps.journal

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("today" to "2026-12-16") + m)
    private fun d(s: String) = LocalDate.parse(s)

    @Test fun defaults() {
        // Written 13, 14, 15 Dec but not 12 or 16 -> streak 3, waiting for today. December: 10, 11, 13, 14, 15 = 5 of 16 days.
        // Moods in the last 7 days (10-16 Dec): 4, 2, 4, 5 (15 Dec has none) = 15 / 4 = 3.75 -> 3.8, rounds to 4 "good".
        // Words: 11 + 10 + 5 + 7 + 7 + 8 = 48.
        val o = run()
        assertEquals("Not written yet", o.items[0].second)
        assertEquals("3 days (write today to keep it going)", o.items[1].second)
        assertEquals("3 days", o.items[2].second)
        assertEquals("5 of 16 days", o.items[3].second)
        assertEquals("3.8 (good); no moods the week before", o.items[4].second)
        assertEquals("2025: First winter rain in Lahore. Chai with Ammi on the veranda.", o.items[5].second)
        assertEquals("6 entries, 48 words, since 2025-12-16", o.items[6].second)
        assertTrue(o.text!!.startsWith("2026-12-15 Tue · 8 words\nTired after the wedding.\nPaid the electricity bill."))
    }

    @Test fun streaks() {
        val days = setOf(d("2026-12-01"), d("2026-12-02"), d("2026-12-03"), d("2026-12-04"), d("2026-12-15"), d("2026-12-16"))
        assertEquals(2, currentStreak(days, today)); assertEquals(4, longestStreak(days))
        assertEquals(0, currentStreak(setOf(d("2026-12-14")), today))
        // Across a month end: 30 Nov, 1 Dec, 2 Dec.
        assertEquals(3, longestStreak(setOf(d("2026-11-30"), d("2026-12-01"), d("2026-12-02"))))
    }

    @Test fun writtenTodayAndSearch() {
        val text = "2026-12-01, 2, Bad day at work\n2026-12-08, 4, Good day at the park\n2026-12-16, 5, Rain and pakoras"
        val o = run(mapOf("entries" to text, "search" to "DAY"))
        assertEquals("Written: 3 words", o.items[0].second); assertEquals("1 day", o.items[1].second)
        // Last 7 days (10-16 Dec): 5; week before (3-9 Dec): 4.
        assertEquals("5.0 (great), week before 4.0", o.items[4].second)
        assertTrue(o.text!!.startsWith("2 entries with \"DAY\":"))
        assertEquals("No entry has \"mango\".", run(mapOf("entries" to text, "search" to "mango")).text)
    }

    @Test fun moodIsOptional() {
        val e = parseEntries("2026-12-10, Went out, bought milk\n2026-12-11, -, Quiet day\n2026-12-12, 5, Eid shopping, so tired", today)
        assertEquals(listOf(null, null, 5), e.map { it.mood })
        assertEquals(listOf("Went out, bought milk", "Quiet day", "Eid shopping, so tired"), e.map { it.text })
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseEntries("", today) }
        assertThrows(InputError::class.java) { parseEntries("Dear diary", today) }
        val e = assertThrows(InputError::class.java) { parseEntries("2026-12-10, 7, Too happy", today) }
        assertTrue(e.message!!.contains("1 (very low) to 5 (great)"))
        assertThrows(InputError::class.java) { parseEntries("2026-12-17, 3, Tomorrow", today) }
        assertThrows(InputError::class.java) { parseEntries("2026-02-30, 3, No such day", today) }
        assertThrows(InputError::class.java) { parseEntries("2026-12-10 went out", today) }
        assertThrows(InputError::class.java) { parseEntries("2026-12-10, 4.5, half good", today) }
        assertThrows(InputError::class.java) { parseEntries("2026-12-10, 3,", today) }
        assertThrows(InputError::class.java) { parseEntries("2026-12-10, 3", today) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
    }
}
