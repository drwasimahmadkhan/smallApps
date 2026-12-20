package com.smallapps.dailygratitude

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Counts 10-16 Dec: 3, 2, 3, 3, 3, 3, 2 = 19. Today has 2 of 3, so the streak counts back from the 15th: 15, 14, 13, 12 = 4 (11th had 2).
        // "Ammi" is on 10, 11, 13, 15 Dec; "chai" on 11, 12, 15; "finished" and "Nani" on 10 and 14.
        // 16 Dec is day 350 of 2026, 350 mod 10 = 0, the first prompt. No entry is a week old, so look back to the oldest, 10 Dec.
        val o = run()
        assertEquals("2 of 3 written. 1 more to go", o.items[0].second)
        assertEquals("4 days (finish today to keep it going)", o.items[1].second)
        assertEquals("4 days", o.items[2].second)
        assertEquals("7 of 7 days written, 19 good things", o.items[3].second)
        assertEquals("19 good things on 7 days", o.items[4].second)
        assertEquals("Ammi (4 days), Chai (3 days), Finished (2 days), Nani (2 days)", o.items[5].second)
        assertEquals("Someone who helped you today", o.items[6].second)
        assertEquals("2026-12-10 (6 days ago): Fresh paratha from Ammi; Finished my assignment; Called Nani", o.items[7].second)
        assertEquals(listOf("2026-12-16", "2", "Woke up early for Fajr; Kids laughing at breakfast"), o.rows[0])
    }

    @Test fun twoADay() {
        // With a goal of 2 every day from 10 to 16 Dec counts, today included: 7 days.
        val o = run(mapOf("goal" to "2"))
        assertEquals("7 days", o.items[1].second); assertEquals("7 days", o.items[2].second); assertEquals("2 of 2 written. Well done", o.items[0].second)
    }

    @Test fun missedDays() {
        // On 18 Dec nothing was written on the 17th or 18th: the streak is 0. Last 7 days are 12-18 Dec: 5 days, 3+3+3+3+2 = 14 things.
        // The newest entry at least a week old is 11 Dec. Day 352 mod 10 = 2.
        val o = run(mapOf("today" to "2026-12-18"))
        assertEquals("Nothing yet. Write 3 good things", o.items[0].second)
        assertEquals("0 days", o.items[1].second)
        assertEquals("5 of 7 days written, 14 good things", o.items[3].second)
        assertEquals("2026-12-11 (7 days ago): Sunny winter morning; Ammi's chai", o.items[7].second)
        assertEquals("Something you ate and enjoyed", o.items[6].second)
        assertEquals(listOf("2026-12-17", "0", "—"), o.rows[1])
    }

    @Test fun mergeAndEmpty() {
        val today = LocalDate.parse("2026-12-16")
        assertEquals(listOf("A", "B", "C"), parseJournal("2026-12-16: A\n2026-12-16, B; C", today)[today])
        val o = run(mapOf("journal" to ""))
        assertEquals("In a week you can look back here", o.items[7].second); assertEquals("0 good things on 0 days", o.items[4].second)
        assertEquals("Keep writing; themes show up after a few days", o.items[5].second)
    }

    @Test fun bad() {
        val today = LocalDate.parse("2026-12-16")
        assertThrows(InputError::class.java) { parseJournal("2026-12-17: Tomorrow", today) }
        assertThrows(InputError::class.java) { parseJournal("2026-12-15:", today) }
        assertThrows(InputError::class.java) { parseJournal("15/12/2026: Chai", today) }
        assertThrows(InputError::class.java) { parseJournal("hello", today) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "many")) }
    }
}
