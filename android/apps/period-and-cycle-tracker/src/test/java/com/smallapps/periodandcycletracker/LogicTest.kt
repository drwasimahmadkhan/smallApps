package com.smallapps.periodandcycletracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Gaps 28, 29, 27, 29 -> average 28 (rounded from 28.25). 24 Nov + 28 days = 22 Dec; ovulation 8 Dec.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun privacyNote() {
        assertTrue(run().note.contains("Android cloud backup is disabled for your cycle data."))
    }

    @Test fun next() {
        val o = run()
        assertEquals("Tuesday, 22 December 2026", o.items[0].second); assertEquals("28 days", o.items[1].second); assertEquals("23", o.items[2].second)
        assertEquals("2026-12-03 to 2026-12-09", o.items[3].second); assertEquals(listOf("2026-08-03", "28 days"), o.rows[0])
    }
    @Test fun rollsForward() { assertEquals("Tuesday, 19 January 2027", run(mapOf("today" to "2027-01-10")).items[0].second) }
    @Test fun late() { val o = run(mapOf("today" to "2026-12-24")); assertTrue(o.note.startsWith("Today is 2 days past")); assertEquals("31", o.items[2].second) }
    @Test fun badGap() {
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-01-01\n2026-01-05")) }
        assertThrows(InputError::class.java) { run(mapOf("starts" to "2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("length" to "0")) }
    }
}
