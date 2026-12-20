package com.smallapps.partyplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Coming: Khalid 2+3, Rubina 1+0, neighbours 4+2 = 7 adults, 5 children. Maybe: Faraz & Hina 2+1, Asad 1 = 4; no reply: Javed 2.
        // At 50%: adults 7 + (3 + 2) x 0.5 = 9.5 -> 10; children 5 + 1 x 0.5 = 5.5 -> 6. Portions 10 + 6 x 0.5 = 13 x Rs 1,500 = Rs 19,500.
        val o = run()
        assertEquals("In 4 days, Sunday, 20 December 2026", o.items[0].second)
        assertEquals("12 people (7 adults, 5 children) from 3 invites", o.items[1].second)
        assertEquals("4 people maybe, 2 people with no reply", o.items[2].second)
        assertEquals("16 people (10 adults, 6 children)", o.items[3].second)
        assertEquals("Rs 19,500 for 13 adult portions", o.items[4].second)
        assertEquals("18 people", o.items[5].second)
        assertEquals("2 of 6 done, 1 overdue", o.items[6].second)
        assertEquals("Bilal 2, Ammi 1, Sara 1", o.items[7].second)
        assertEquals("Uncle Javed (no reply), Faraz & Hina (maybe), Asad (maybe)", o.items[8].second)
        assertEquals("Coming: Khalid family (5), Aunty Rubina (1), Neighbours (Butt sahib) (6)\nMaybe: Faraz & Hina (3), Asad (1)\nNo reply: Uncle Javed (2)\nNot coming: Saima (3)", o.text)
        assertEquals(listOf("Overdue by 1 day", "Due today", "Due in 2 days", "Due in 3 days", "Done", "Done"), o.rows.map { it[3] })
        assertEquals(listOf("Buy decorations", "Bilal", "2026-12-15", "Overdue by 1 day"), o.rows[0])
    }

    @Test fun foodSettings() {
        // Nobody unsure counted: 7 adults + 5 children at half = 9.5 portions x 1,500 = 14,250.
        assertEquals("Rs 14,250 for 9.5 adult portions", run(mapOf("maybe" to "0")).items[4].second)
        // Everyone counted, children eat a full portion, Rs 1,000 each: 12 adults + 6 children = 18 x 1,000.
        val o = run(mapOf("maybe" to "100", "child" to "100", "cost" to "1000"))
        assertEquals("18 people (12 adults, 6 children)", o.items[3].second); assertEquals("Rs 18,000 for 18 adult portions", o.items[4].second)
    }

    @Test fun partyDayAndLateTasks() {
        val o = run(mapOf("tasks" to "Return chairs, Bilal, 2026-12-21\nCake, , 2026-12-20, done", "today" to "2026-12-20"))
        assertEquals("Today!", o.items[0].second); assertEquals("Due after the party", o.rows[0][3]); assertEquals("Anyone", o.rows[1][1])
        assertEquals("Was 2 days ago", run(mapOf("today" to "2026-12-22")).items[0].second)
        assertEquals("No tasks yet", run(mapOf("tasks" to "")).items[6].second)
        assertEquals("3 people (2 adults, 1 child) from 1 invite", run(mapOf("guests" to "Ali, 2, 1, yes")).items[1].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseGuests("") }
        assertThrows(InputError::class.java) { parseGuests("Ali, two, 0, yes") }
        assertThrows(InputError::class.java) { parseGuests("Ali, 1.5, 0, yes") }
        assertThrows(InputError::class.java) { parseGuests("Ali, 0, 0, yes") }
        assertThrows(InputError::class.java) { parseGuests("Ali, 1, 0, perhaps") }
        assertThrows(InputError::class.java) { parseTasks("Cake, Sara, 18 Dec") }
        assertThrows(InputError::class.java) { parseTasks("Cake, Sara, 2026-12-18, soon") }
        assertThrows(InputError::class.java) { run(mapOf("maybe" to "150")) }
        assertThrows(InputError::class.java) { run(mapOf("cost" to "abc")) }
    }
}
