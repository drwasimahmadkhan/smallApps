package com.smallapps.vaccinationcard

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun dueAndOverdue() {
        // Ali born 1 May 2026: IPV-1 at 14 weeks = 1 May + 98 days = 7 Aug, 131 days before 16 Dec (24 + 30 + 31 + 30 + 16).
        // Ammi's flu 20 Oct 2025 + 1 year = 20 Oct 2026, 57 days late (11 + 30 + 16). 9-month doses on 1 Feb 2027, 47 days away.
        val o = run()
        assertEquals("Ali: IPV-1 (131 days); Ammi: Flu (57 days)", o.items[0].second)
        assertEquals("Ali: MR-1, TCV, IPV-2 (2027-02-01)", o.items[1].second)
        assertEquals("Ali: MR-1, TCV, IPV-2 on Monday, 1 February 2027", o.items[2].second)
        assertEquals("16 for 3 of 3 people", o.items[3].second)
        // 14 of the 19 EPI doses are on the list.
        assertEquals("Ali's EPI doses" to "14 of 19 given; 1 overdue", o.items[4])
    }

    @Test fun table() {
        // Abbu's Td 1 Mar 2017 + 10 years = 1 Mar 2027 (75 days: 15 + 31 + 28 + 1). MR-2 at 15 months = 1 Aug 2027.
        val o = run()
        assertEquals(listOf("Ali", "IPV-1", "2026-08-07", "Overdue by 131 days"), o.rows[0])
        assertEquals(listOf("Abbu", "Tetanus (Td)", "2027-03-01", "Due in 75 days"), o.rows[5])
        assertEquals(listOf("Ali", "MR-2", "2027-08-01", "Due in 228 days"), o.rows[6])
        assertEquals(listOf("Abbu", "Tetanus (Td)", "2017-03-01", "Given"), o.rows[7])
    }

    @Test fun namesAndRepeats() {
        assertEquals("Pentavalent-1", epiFor("Penta-I")!!.name); assertEquals("OPV-3", epiFor("polio 3")!!.name)
        assertEquals("MR-2", epiFor("Measles-II")!!.name); assertNull(epiFor("Flu"))
        // A newer flu shot replaces the old next date; without the EPI check only that is listed.
        val o = run(mapOf("doses" to "Ammi, Flu, 2025-10-20, every 1 year\nAmmi, flu, 2026-11-01, every 1 year", "epi" to "false"))
        assertEquals("Nothing", o.items[0].second); assertEquals("Ammi: flu on Monday, 1 November 2027", o.items[2].second); assertEquals(4, o.items.size)
        assertEquals(LocalDate.of(2027, 5, 1), nextFrom(LocalDate.of(2026, 11, 1), "6 months", "x"))
    }

    @Test fun badInput() {
        val fam = parsePeople("Ali, 2026-05-01\nAmmi")
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseDoses("Sara, BCG, 2026-05-02", fam, today) }
        assertThrows(InputError::class.java) { parseDoses("Ali, BCG, 2026-04-02", fam, today) }
        assertThrows(InputError::class.java) { parseDoses("Ali, BCG", fam, today) }
        assertThrows(InputError::class.java) { parseDoses("Ammi, Flu, 2026-11-01, sometime", fam, today) }
        assertThrows(InputError::class.java) { parsePeople("Ali, 2026-05-01\nali, 2026-05-01") }
        assertThrows(InputError::class.java) { run(mapOf("people" to "Baby, 2027-01-01", "doses" to "")) }
        val e = assertThrows(InputError::class.java) { parsePeople("") }
        assertEquals("Add at least one family member.", e.message)
    }
}
