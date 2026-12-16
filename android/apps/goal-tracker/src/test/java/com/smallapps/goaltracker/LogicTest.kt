package com.smallapps.goaltracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Umrah: 1 Jul 2026 to 30 Jun 2027 is 364 days; 168 used by 16 Dec = 46%. 2 of 5 = 40%, gap 6 points: on track. 196 days left.
        // IELTS: 1 Oct 2026 to 28 Feb 2027 is 150 days; 76 used = 51%. 1 of 3 = 33%, gap 17 points > 15: behind. 74 days left.
        val o = run()
        assertEquals(listOf("Save for Umrah", "2 of 5 (40%)", "46%", "196", "Save Rs 2.5 lakh", "On track"), o.rows[0])
        assertEquals(listOf("Pass IELTS with band 7", "1 of 3 (33%)", "51%", "74", "10 practice tests", "Behind"), o.rows[1])
        assertEquals("1 of 2", o.items[0].second)
        assertEquals("3 of 8", o.items[1].second)
        assertEquals("None", o.items[2].second)
        assertEquals("10 practice tests (Pass IELTS with band 7), due 2026-12-31", o.items[3].second)
    }

    @Test fun wideMarginAndOverdue() {
        assertEquals("On track", run(mapOf("margin" to "20")).rows[1][5])
        // On 5 Jan 2027 the 31 Dec practice-test milestone is overdue.
        val o = run(mapOf("today" to "2027-01-05"))
        assertEquals("Behind: milestone overdue", o.rows[1][5])
        assertEquals("10 practice tests (Pass IELTS with band 7)", o.items[2].second)
    }

    @Test fun achievedAndLate() {
        val o = run(mapOf("goals" to "# Learn to drive, 2026-01-01, 2026-06-30\nLearner licence, done\nPass test, done\n# Lose 5 kg, 2026-09-01, 2026-12-01\nLose 2 kg, 2026-10-01, done\nLose 5 kg"))
        assertEquals("Achieved", o.rows[0][5]); assertEquals("100%", o.rows[0][2]); assertEquals("0", o.rows[0][3])
        assertEquals("Past target date", o.rows[1][5])
        assertEquals("No dated milestone ahead", o.items[3].second)
    }

    @Test fun timeShare() {
        val g = Goal("x", LocalDate.parse("2026-01-01"), LocalDate.parse("2026-01-11"))
        assertEquals(30.0, timeUsed(g, LocalDate.parse("2026-01-04")), 1e-9)
        assertEquals(0.0, timeUsed(g, LocalDate.parse("2025-12-01")), 1e-9)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseGoals("Milestone first, 2026-01-01") }
        assertThrows(InputError::class.java) { parseGoals("# Goal, 2026-05-01, 2026-04-01\nStep") }
        assertThrows(InputError::class.java) { parseGoals("# Goal, 2026-01-01, 2026-04-01") }
        assertThrows(InputError::class.java) { parseGoals("# Goal, 2026-01-01\nStep") }
        val e = assertThrows(InputError::class.java) { parseGoals("# Goal, 2026-01-01, 2026-04-01\nStep, 2026-02-31") }
        assertTrue(e.message!!.contains("line 2"))
    }
}
