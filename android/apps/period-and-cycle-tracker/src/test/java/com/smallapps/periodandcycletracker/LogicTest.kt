package com.smallapps.periodandcycletracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Gaps 28, 29, 27, 29 -> average 28 (rounded from 28.25). 24 Nov + 28 days = 22 Dec; ovulation 8 Dec, fertile 3 to 9 Dec.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun privacyNote() {
        assertTrue(run().note.contains("Android cloud backup is disabled for your cycle data."))
    }

    @Test fun next() {
        val o = run()
        assertEquals("Tuesday, 22 December 2026", o.items[0].second); assertEquals("28 days", o.items[1].second); assertEquals("23", o.items[2].second)
        assertEquals("Saturday, 26 December 2026", o.items[3].second)
        assertEquals("2026-12-03 to 2026-12-09", o.items[4].second); assertEquals("27 and 29 days", o.items[5].second)
        assertEquals(listOf("2026-08-03", "28 days"), o.rows[0])
    }
    @Test fun rollsForwardWhenLongUnlogged() {
        // 10 Jan 2027 is 47 days after 24 Nov (19 days late): the 22 Dec period was surely missed in the log, so the next is 22 Dec + 28 = 19 Jan.
        val o = run(mapOf("today" to "2027-01-10"))
        assertEquals("Tuesday, 19 January 2027", o.items[0].second); assertTrue(o.note.startsWith("No start has been logged for 47 days"))
    }
    @Test fun late() {
        // 28 Dec is 6 days after the expected 22 Dec: still shown as 22 Dec, marked late (it used to jump to 19 Jan).
        val o = run(mapOf("today" to "2026-12-28")); assertEquals("Tuesday, 22 December 2026 (6 days late)", o.items[0].second)
        assertTrue(o.note.startsWith("Today is 6 days past")); assertEquals("35", o.items[2].second)
    }
    @Test fun badGap() {
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-01-01\n2026-01-05")) }
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-01-01\n2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("length" to "0")) }
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-11-24\n2026-12-20")) }.message!!.contains("after today"))
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-11-24\n24/12/2026")) }
    }
}
