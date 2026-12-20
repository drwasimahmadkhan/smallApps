package com.smallapps.simplecalendarnotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun december() {
        // 1 December 2026 is a Tuesday (1 Jan 2026 is a Thursday, 334 days earlier = 47 weeks + 5 days), so 16 Dec is a Wednesday.
        val o = run()
        assertEquals("Today, Wed 16 Dec" to "Pay school fee (last date); Call the plumber about the geyser", o.items[0])
        assertEquals("1: Fri 18 Dec, Ali's parent-teacher meeting 9 am", o.items[1].second)
        assertEquals("In December 2026" to "7 notes on 6 days", o.items[2])
        assertEquals("Wed 16 Dec (2 notes)", o.items[3].second)
        assertEquals("December 2026\n Mo  Tu  We  Th  Fr  Sa  Su\n      1   2*  3   4   5   6\n  7   8   9  10* 11  12  13\n" +
            " 14  15 [16] 17  18* 19  20\n 21  22  23  24  25* 26  27\n 28  29  30  31*\n* has notes, [ ] today", o.text)
        assertEquals(listOf("2026-12-25", "Fri", "Quaid-e-Azam Day, holiday (every year)"), o.rows[5])
        assertEquals(7, o.rows.size)
    }

    @Test fun searchAndOtherMonths() {
        // The birthday's next date is 14 March 2027, a Sunday (1 Jan 2027 is a Friday; 72 days later).
        val s = run(mapOf("search" to "Birthday"))
        assertEquals("1 found", s.items[4].second); assertEquals(listOf("2027-03-14", "Sun", "Sara's birthday (every year)"), s.rows[0])
        val m = run(mapOf("month" to "2027-03"))
        assertEquals("In March 2027" to "1 note on 1 day", m.items[2])
        assertEquals(" Mo  Tu  We  Th  Fr  Sa  Su", m.text!!.lines()[1]); assertEquals("  1   2   3   4   5   6   7", m.text!!.lines()[2])
        // A yearly 29 February note shows on the 28th in 2027.
        val leap = run(mapOf("notes" to "02-29: Leap day dinner", "month" to "2027-02"))
        assertEquals("2027-02-28", leap.rows[0][0])
        assertEquals(LocalDate.parse("2028-02-29"), parseNotes("02-29: x")[0].nextFrom(LocalDate.parse("2028-01-01")))
    }

    @Test fun quietDay() {
        val o = run(mapOf("notes" to "2026-12-01: Started diary", "today" to "2026-12-20"))
        assertEquals("Nothing noted", o.items[0].second); assertEquals("Nothing noted", o.items[1].second); assertEquals("—", o.items[3].second)
        assertEquals("No note has \"zzz\"", run(mapOf("search" to "zzz")).items[4].second)
        assertEquals(java.time.YearMonth.of(2026, 12), parseMonth("", today))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseNotes("Dentist on Friday") }
        assertThrows(InputError::class.java) { parseNotes("2026-02-30: x") }
        assertThrows(InputError::class.java) { parseNotes("02-30: x") }
        assertThrows(InputError::class.java) { parseNotes("2026-12-16:") }
        assertThrows(InputError::class.java) { parseNotes("12-25-2026: Christmas") }
        assertEquals("10 am dentist", parseNotes("2026-12-16 10 am dentist")[0].text)
        assertThrows(InputError::class.java) { parseMonth("2026-13", today) }
        assertThrows(InputError::class.java) { parseMonth("December", today) }
        val e = assertThrows(InputError::class.java) { run(mapOf("month" to "12-2026")) }
        assertEquals("Write the month as YYYY-MM, like 2026-12.", e.message)
    }
}
