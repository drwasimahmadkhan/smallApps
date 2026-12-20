package com.smallapps.contactfollowup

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
        // Usman: 1 Oct + 60 days = 30 Nov, 16 days overdue and 76 days since the last call. Ahmed: 15 Dec. Bilal: 12 Dec + 3 = 15 Dec.
        // Phupho: 20 Nov + 30 = 20 Dec; Dr Sana: 20 Dec. Both in 4 days.
        val o = run()
        assertEquals("Usman, Ahmed (plumber), Bilal (client)", o.items[0].second)
        assertEquals("Phupho Nasreen, Dr Sana's clinic", o.items[1].second)
        assertEquals("Usman, 76 days", o.items[2].second)
        assertEquals("5", o.items[3].second)
        assertEquals(listOf("Usman", "2026-10-01", "2026-11-30", "Overdue 16 days", ""), o.rows[0])
        assertEquals(listOf("Bilal (client)", "2026-12-12", "2026-12-15", "Overdue 1 day", "invoice follow-up"), o.rows[2])
        assertEquals("In 4 days", o.rows[3][3])
    }

    @Test fun windowAndToday() {
        val o = run(mapOf("window" to "3", "list" to "Ali, 2026-12-09, 7\nSara, 2026-12-16, 2026-12-25, about the rishta, and dates"))
        assertEquals("Ali", o.items[0].second); assertEquals("Call today", o.rows[0][3])
        assertEquals("Nobody", o.items[1].second)
        assertEquals("about the rishta, and dates", o.rows[1][4])
    }

    @Test fun allCaughtUp() {
        val o = run(mapOf("list" to "Ali, 2026-12-16, 14 days"))
        assertEquals("Nobody, all caught up", o.items[0].second); assertEquals("2026-12-30", o.rows[0][2])
    }

    @Test fun parse() { assertEquals(LocalDate.parse("2027-01-05"), parseContacts("Ali, 2026-12-06, 30", today)[0].due) }

    @Test fun groupedNumbersAndNotesStayWhole() {
        // Before: split(",") read "1,000 days" as 1 day and turned the note "owes Rs 8,400" into "owes Rs 8, 400".
        // 1 Dec 2026 + 1,000 days: +365 to 1 Dec 2027, +366 to 1 Dec 2028 (leap Feb), +31 to 1 Jan 2029 = 762; 238 more is day 239 of 2029 = 27 Aug.
        val c = parseContacts("Ali, 2026-12-01, 1,000 days, owes Rs 8,400, call after Asr", today)[0]
        assertEquals(LocalDate.parse("2029-08-27"), c.due)
        assertEquals("owes Rs 8,400, call after Asr", c.note)
        // "1 day" and "7d" are read as days; 15 Dec + 1 day = 16 Dec, which is today.
        assertEquals(LocalDate.parse("2026-12-16"), parseContacts("Sana, 2026-12-15, 1 day", today)[0].due)
        assertEquals(LocalDate.parse("2026-12-17"), parseContacts("Sana, 2026-12-10, 7d", today)[0].due)
        // No spaces after the commas: still name, date, days.
        assertEquals(LocalDate.parse("2026-12-17"), parseContacts("Flat 12,2026-12-10,7", today)[0].due)
        assertEquals("Call today", run(mapOf("list" to "Sana, 2026-12-15, 1 day")).rows[0][3])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseContacts("", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-20, 7", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10, 2026-12-01", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10, 0", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10, -5", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10, 2.5 days", today) }
        assertThrows(InputError::class.java) { parseContacts("Ali, 2026-12-10, 12,5", today) }
        val e = assertThrows(InputError::class.java) { parseContacts("Ali, 10/12/2026, 7", today) }
        assertTrue(e.message!!.contains("YYYY-MM-DD"))
    }
}
