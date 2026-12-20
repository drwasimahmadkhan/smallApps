package com.smallapps.symptomtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun summary() {
        // 3 to 16 Dec. Headache on 6 days: 7, 6, 8, 4, 3, 2 = 30 / 6 = 5.0. Symptoms on 11 days, so 3 free (6, 10, 14 Dec).
        // Severe (7+): 3 Dec and 7 Dec. First half 3-9 Dec: headache 7, 6, 8 = 7.0; second half 10-16 Dec: 4, 3, 2 = 3.0.
        val o = run()
        assertEquals("Headache, 6 of 14 days", o.items[0].second)
        assertEquals("Headache 8/10 on Mon 7 Dec", o.items[1].second)
        assertEquals("3 of 14", o.items[2].second)
        assertEquals("2", o.items[3].second)
        assertEquals("Headache trend" to "Getting better: average 7.0 in the first 7 days, 3.0 in the last 7", o.items[4])
        assertEquals("5.0 over 6 entries", o.items[5].second)
    }

    @Test fun table() {
        // Acidity 4, 5, 3 = 4.0 (4.5 then 3.0: better); back pain 3, 5 = 4.0 (3 then 5: worse). Ties on days go to the higher average, then by name.
        val o = run()
        assertEquals(listOf("Headache", "6", "5.0", "8", "2 on Tue 15 Dec", "Better"), o.rows[0])
        assertEquals(listOf("Acidity", "3", "4.0", "5", "3 on Wed 16 Dec", "Better"), o.rows[1])
        assertEquals(listOf("Back pain", "2", "4.0", "5", "5 on Sat 12 Dec", "Worse"), o.rows[2])
    }

    @Test fun focus() {
        val o = run(mapOf("focus" to "back pain"))
        assertEquals("Back pain trend" to "Getting worse: average 3.0 in the first 7 days, 5.0 in the last 7", o.items[4])
        assertEquals("Tue 8 Dec  ###" + " ".repeat(9) + "3", o.text!!.lines()[0])
        val none = run(mapOf("focus" to "fever"))
        assertEquals("Fever trend" to "No entries in this period", none.items[4]); assertNull(none.text)
        assertEquals("Same", trend(listOf(4, 5), listOf(4)))
    }

    @Test fun zeroMeansGone() {
        // Headache 6 on 14 Dec, then logged as 0 on 15 and 16 Dec: 1 day with a headache, 13 symptom-free days, average (6 + 0 + 0) / 3 = 2.0.
        val o = run(mapOf("log" to "2026-12-14, Headache, 6\n2026-12-15, Headache, 0\n2026-12-16, headache, 0"))
        assertEquals("Headache, 1 of 14 days", o.items[0].second); assertEquals("13 of 14", o.items[2].second)
        assertEquals("2.0 over 3 entries", o.items[5].second); assertEquals(listOf("Headache", "1", "2.0", "6"), o.rows[0].subList(0, 4))
    }

    @Test fun emptyPeriod() {
        val o = run(mapOf("log" to "2026-10-01, Cough, 4"))
        assertEquals("No entries in the last 14 days", o.items[0].second); assertEquals("14 of 14", o.items[2].second); assertEquals(0, o.rows.size)
    }

    @Test fun badInput() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseLog("2026-12-07, Headache", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-07, Headache, 11", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-07, , 5", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-30, Headache, 5", today) }
        val e = assertThrows(InputError::class.java) { parseLog("2026-12-07, Headache, bad", today) }
        assertEquals("Enter a valid number for Severity on line 1.", e.message)
    }
}
