package com.smallapps.mooddiary

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun privacyNote() {
        assertTrue(run().note.contains("Android cloud backup is disabled for your diary."))
    }

    @Test fun week() {
        // 10 to 16 Dec: 3 + 4 + 5 + 4 + 2 + 3 + 4 = 25 / 7 = 3.57 -> 3.6 (good). The week before has 8 Dec (3) and 9 Dec (2) = 2.5, so +1.1.
        val o = run()
        assertEquals("3.6 of 5 (good)", o.items[0].second)
        assertEquals("+1.1 (was 2.5)", o.items[1].second)
        assertEquals("Sat 12 Dec (great): cousin's mehndi #family #friends", o.items[2].second)
        assertEquals("Mon 14 Dec (bad): deadline stress #work", o.items[3].second)
        assertEquals("7 of 7", o.items[4].second)
        // Entries every day from 8 to 16 Dec.
        assertEquals("9 days", o.items[5].second)
    }

    @Test fun tagsAndChart() {
        // #family on 11, 12, 16 Dec: (4 + 5 + 4) / 3 = 4.3; #friends 5; #work on 14 and 15 Dec: 2.5.
        val o = run()
        assertEquals("#friends 5.0 (1 day), #family 4.3 (3 days), #work 2.5 (2 days)", o.items[6].second)
        assertEquals("Thu 10 Dec  ###    3 okay", o.text!!.lines()[0])
        assertEquals("Sat 12 Dec  #####  5 great", o.text!!.lines()[2])
        assertEquals(listOf("2026-12-16", "4 good", "good sleep #family"), o.rows[0])
    }

    @Test fun wordsAndGaps() {
        // Two entries on 15 Dec (great and bad) average 3.5; nothing on 16 Dec so the streak counts back from yesterday.
        val o = run(mapOf("log" to "2026-12-15, great, eid\n2026-12-15, bad\n2026-12-13, ok"))
        assertEquals("3.3 of 5 (okay)", o.items[0].second)
        assertEquals("1 day", o.items[5].second)
        assertEquals("Not enough entries to compare", o.items[1].second)
        assertEquals("Sun 13 Dec  ###    3 okay", o.text!!.lines()[3])
        assertEquals(LocalDate.of(2026, 12, 13), parseDiary("2026-12-13, 3", LocalDate.of(2026, 12, 16))[0].date)
    }

    @Test fun lowMood() {
        val o = run(mapOf("log" to "2026-12-14, 2\n2026-12-15, 1\n2026-12-16, 2"))
        assertTrue(o.note.startsWith("Your mood has been low for a while."))
        assertEquals("1.7 of 5 (bad)", o.items[0].second)
    }

    @Test fun badInput() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseDiary("2026-12-14", today) }
        assertThrows(InputError::class.java) { parseDiary("2026-12-14, 7", today) }
        assertThrows(InputError::class.java) { parseDiary("2026-12-14, sad", today) }
        assertThrows(InputError::class.java) { parseDiary("2026-12-20, 3", today) }
        val e = assertThrows(InputError::class.java) { parseDiary("", today) }
        assertEquals("Add at least one day, like \"2026-12-14, 4, met friends\".", e.message)
    }
}
