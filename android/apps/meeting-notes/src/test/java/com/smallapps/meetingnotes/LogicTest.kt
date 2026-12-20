package com.smallapps.meetingnotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("date" to "2026-12-14") + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // 5 actions, Bilal's done. On 16 Dec: Sana's (15 Dec) is 1 day late, Ali's (18 Dec) is due in 2 days, Hina's (31 Dec) in 15.
        val o = run()
        assertEquals("5 (4 open, 1 done)", o.items[0].second)
        assertEquals("Sana: Call Lahore distributor about payment (due 2026-12-15)", o.items[1].second)
        assertEquals("Ali: Send quotation to Hashoo Foods (2026-12-18)", o.items[2].second)
        assertEquals("Ali 1, Hina 1, Sana 1, Unassigned 1", o.items[3].second)
        assertEquals("2", o.items[4].second); assertEquals("None", o.items[5].second)
        assertEquals(listOf("Sana", "Call Lahore distributor about payment", "2026-12-15", "Overdue 1 day"), o.rows[1])
        assertEquals(listOf("Unassigned", "Order new visiting cards", "—", "No date"), o.rows[4])
        assertTrue(o.text!!.startsWith("Weekly sales meeting, Monday, 14 December 2026\nAttendees: Ali, Sana, Bilal, Hina\n\nNotes\n- Sales in November were Rs 4.2 million, 8% up"))
        assertTrue(o.text!!.contains("Decisions\n- Offer 2% discount for payment within 7 days\n- Next meeting on Monday 21 December"))
        assertTrue(o.text!!.endsWith("[x] Bilal: Update price list\n[ ] Hina: Prepare December sales report (due 2026-12-31)\n[ ] Unassigned: Order new visiting cards"))
    }

    @Test fun openOnlyAndStrangers() {
        val o = run(mapOf("openOnly" to "true"))
        assertEquals(4, o.rows.size); assertTrue(o.rows.none { it[3] == "Done" })
        val s = run(mapOf("notes" to "[X] Kamran Ahmed: Book the hall by 2027-01-05\n[ ] Hina Rauf: Send invites by 2026-12-16"))
        assertEquals("Kamran Ahmed", s.items[5].second) // Hina Rauf matches attendee Hina by first name
        assertEquals("Due today", s.rows[1][3]); assertEquals("Done", s.rows[0][3])
        assertEquals("0", s.items[4].second)
    }

    @Test fun parsing() {
        val m = parseNotes("- Budget is tight\n* Call at 10:30 sharp\nDecided: hire one more rider\n[ ] Call bank at 10:30 sharp\n[ ] Ask the bank manager about limits: compare offers\n[] Ali: buy toner by Friday")
        assertEquals(listOf("Budget is tight", "Call at 10:30 sharp"), m.notes)
        assertEquals(listOf("hire one more rider"), m.decisions)
        assertNull(m.actions[0].owner); assertEquals("Call bank at 10:30 sharp", m.actions[0].task)
        assertNull(m.actions[1].owner) // more than three words before the colon is not a name
        assertEquals(Action("Ali", "buy toner by Friday", null, false), m.actions[2]) // "Friday" is not a date, so it stays in the task
        assertEquals("Overdue 3 days", status(Action("A", "x", LocalDate.parse("2026-12-13"), false), LocalDate.parse("2026-12-16")))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseNotes("[ ] Ali: pay rent by 2026-02-30") }
        assertTrue(e.message!!.contains("not a real calendar date"))
        assertThrows(InputError::class.java) { parseNotes("[ ]") }
        assertThrows(InputError::class.java) { parseNotes("   ") }
        assertThrows(InputError::class.java) { run(mapOf("date" to "14-12-2026")) }
        assertThrows(InputError::class.java) { run(mapOf("today" to "")) }
    }
}
