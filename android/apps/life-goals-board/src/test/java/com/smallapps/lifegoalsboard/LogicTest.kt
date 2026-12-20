package com.smallapps.lifegoalsboard

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private val boardStart = LocalDate.parse("2026-01-01")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun expectedShare() {
        // 1 Jan 2026 to 31 Mar 2027 is 365 + 31 + 28 + 31 = 455 - 1 = 454 days; 349 have passed by 16 Dec: 349 / 454 = 76.9%.
        assertEquals(76.87, expected(boardStart, LocalDate.parse("2027-03-31"), today), 0.01)
        assertEquals(0.0, expected(LocalDate.parse("2027-01-01"), LocalDate.parse("2027-12-31"), today), 0.0)
        assertEquals(100.0, expected(boardStart, LocalDate.parse("2026-06-30"), today), 0.0)
    }

    @Test fun defaults() {
        // Umrah 40% vs 76.9% expected, ACCA (from 1 Sep 2025) 30% vs 471/1033 = 45.6%, driving 10% vs 349/545 = 64%: behind.
        // Savings 45% vs 349/729 = 47.9%: within 10 points, on track. 10K target 31 Oct passed 46 days ago at 80%.
        val o = run()
        assertEquals("6 in 5 areas, 1 done", o.items[0].second)
        assertEquals("50.8%", o.items[1].second) // (40 + 45 + 80 + 30 + 100 + 10) / 6 = 50.83
        assertEquals("Perform Umrah with parents, Finish ACCA papers, Learn to drive", o.items[2].second)
        assertEquals("Run a 10K (overdue by 46 days)", o.items[3].second)
        assertEquals("Perform Umrah with parents on 2027-03-31 (in 105 days)", o.items[4].second)
        // Table by target date: 10K (31 Oct), Quran (31 Dec), Umrah (31 Mar) ...
        assertEquals(listOf("Run a 10K", "Health", "2026-10-31", "80%", "Overdue by 46 days", "20% now"), o.rows[0])
        // Umrah: 60 points left over 105 days = 3.45 months -> 17.4% a month.
        assertEquals(listOf("Perform Umrah with parents", "Faith", "2027-03-31", "40%", "Behind: 77% expected", "17.4%"), o.rows[2])
        assertEquals("On track", o.rows.first { it[1] == "Money" }[4])
        assertTrue(o.text!!.startsWith("FAITH\n  [ ] Perform Umrah with parents - by 2027-03-31 - 40%\n  [x] Read the Quran with translation - by 2026-12-31 - 100%\nMONEY"))
    }

    @Test fun statuses() {
        val g = Goal("X", "Y", LocalDate.parse("2027-12-31"), 0.0, LocalDate.parse("2027-01-01"))
        assertEquals("Not started yet", status(g, boardStart, today))
        assertEquals("Done", status(g.copy(progress = 100.0), boardStart, today))
        assertEquals("Overdue by 1 day", status(g.copy(target = LocalDate.parse("2026-12-15"), start = null), boardStart, today))
        assertEquals(listOf("Learn to drive", "Finish ACCA papers"), run(mapOf("order" to "Progress")).rows.takeLast(2).map { it[0] }.reversed())
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseGoals("Hajj, Faith, 2030-13-01, 10%") }
        assertTrue(e.message!!.contains("not a real calendar date"))
        assertThrows(InputError::class.java) { parseGoals("Hajj, Faith, 2030-01-01, 120%") }
        assertThrows(InputError::class.java) { parseGoals("Hajj, Faith, 2030-01-01, lots") }
        assertThrows(InputError::class.java) { parseGoals("Hajj, 2030-01-01") }
        assertThrows(InputError::class.java) { parseGoals("Hajj, Faith, 2030-01-01, 10%, 2031-01-01") }
        assertThrows(InputError::class.java) { run(mapOf("list" to "Old goal, Faith, 2025-06-01, 10%")) }
        assertThrows(InputError::class.java) { run(mapOf("list" to "")) }
    }
}
