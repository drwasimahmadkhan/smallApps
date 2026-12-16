package com.smallapps.committeebctracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "2026-12") + m) }
    @Test fun now() {
        // 6 members x 10,000 = 60,000 pot; Dec 2026 is month 3 (index 2), which is "You"; paid 3 x 10,000.
        val o = run()
        assertEquals("60,000.00", o.items[0].second); assertEquals("You", o.items[1].second); assertEquals("2026-12", o.items[2].second)
        assertEquals("30,000.00 of 60,000.00", o.items[3].second); assertEquals("Receiving this month", o.items[4].second); assertEquals("2026-12 ←", o.rows[2][0])
    }
    @Test fun finished() { val o = run(mapOf("now" to "2027-06")); assertEquals("Committee finished", o.items[1].second); assertEquals("Received", o.items[4].second) }
    @Test fun before() { val o = run(mapOf("now" to "2026-09")); assertEquals("Not started", o.items[1].second); assertEquals("0.00 of 60,000.00", o.items[3].second); assertEquals("In 3 months", o.items[4].second) }
    @Test fun notInList() { assertEquals("Name not in list", run(mapOf("me" to "Zara")).items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("members" to "Ali")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "2026-13")) }
        assertThrows(InputError::class.java) { run(mapOf("amount" to "0")) }
    }
}
