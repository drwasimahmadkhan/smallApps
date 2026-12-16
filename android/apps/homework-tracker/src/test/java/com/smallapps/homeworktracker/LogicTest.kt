package com.smallapps.homeworktracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Left: Urdu 2 (overdue), Physics 1.5 (tomorrow), Maths 2 x 50% = 1 (in 2 days), English 3 (in 5), Computer 6 x 75% = 4.5 (in 20) = 12 h.
        // Pace: Urdu 2/1 = 2; +Physics 3.5/1 = 3.5; +Maths 4.5/2 = 2.25; +English 7.5/5 = 1.5; +Computer 12/20 = 0.6. Busiest 3.5 h to 17 Dec.
        val o = run()
        assertEquals("5 assignments, 12 h of work left", o.items[0].second)
        assertEquals("Urdu: Mazmoon on Allama Iqbal", o.items[1].second)
        assertEquals("Physics (1.5 h), Maths (1 h)", o.items[2].second)
        assertEquals("3.5 h until 2026-12-17", o.items[3].second)
        assertEquals("With 2 h a day", o.items[4].first)
        assertEquals("Not enough: 1.5 h a day short; start with Urdu", o.items[4].second)
        assertEquals("1", o.items[5].second)
        assertEquals(listOf("Urdu", "Mazmoon on Allama Iqbal", "2026-12-15", "2", "Overdue 1 day"), o.rows[0])
        assertEquals(listOf("Maths", "Exercise 5.3 all questions", "2026-12-18", "1", "Due in 2 days"), o.rows[2])
        assertEquals(5, o.rows.size)
    }

    @Test fun enoughTime() {
        val o = run(mapOf("perDay" to "4", "showSubmitted" to "true"))
        assertEquals("Enough to finish everything on time", o.items[4].second)
        assertEquals(listOf("Chemistry", "Lab journal", "2026-12-14", "0", "Submitted"), o.rows[5])
    }

    @Test fun allDone() {
        val o = run(mapOf("list" to "Maths, Sums, 2026-12-20, 2, 100%\nUrdu, Essay, 2026-12-10, done"))
        assertEquals("0 assignments, 0 h of work left", o.items[0].second)
        assertEquals("Nothing pending", o.items[3].second); assertEquals("All done", o.items[4].second); assertEquals("2", o.items[5].second)
    }

    @Test fun paceRule() {
        // 3 h due today must all be done today; 4 h due in 4 days -> (3 + 4) / 4 = 1.75 a day, so today's 3 h sets the pace.
        val w = parseWork("A, x, 2026-12-16, 3\nB, y, 2026-12-20, 4")
        assertEquals(3.0, pace(w, today)!!.first, 1e-9)
        assertEquals(1.0, parseWork("A, x, 2026-12-20")[0].hours, 0.0)
        assertEquals(1.5, parseWork("A, x, 2026-12-20, 25%, 2h")[0].left, 1e-9)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseWork("") }
        assertThrows(InputError::class.java) { parseWork("Maths, 2026-12-20") }
        assertThrows(InputError::class.java) { parseWork("Maths, Sums, 2026-12-20, 2, 120%") }
        assertThrows(InputError::class.java) { parseWork("Maths, Sums, 2026-12-20, 2, 3") }
        assertThrows(InputError::class.java) { parseWork("Maths, Sums, 2026-12-20, -2") }
        val e = assertThrows(InputError::class.java) { run(mapOf("perDay" to "0")) }
        assertTrue(e.message!!.contains("Hours per day"))
    }
}
