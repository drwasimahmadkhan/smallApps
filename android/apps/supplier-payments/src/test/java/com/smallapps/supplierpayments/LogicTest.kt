package com.smallapps.supplierpayments

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val d = buildSpec().defaults() + ("today" to "2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    @Test fun defaults() {
        // Open: Ahmed 35,000 (due 10 Dec) + Khan 36,000 + Ahmed 40,000 + City 10,000 = 121,000.
        // Overdue on 16 Dec: City 10,000 and Ahmed 35,000 = 45,000. Due within 7 days: Khan 36,000 (20 Dec).
        val o = run()
        assertEquals("121,000", o.items[0].second); assertEquals("45,000 on 2 bills", o.items[1].second); assertEquals("36,000", o.items[2].second)
        assertEquals("Ahmed Traders (75,000)", o.items[3].second)
        assertEquals("178,500 of 299,500", o.items[4].second); assertEquals("1 of 5", o.items[5].second)
        assertEquals(listOf("City Packaging", "10,000", "2026-12-01", "15 days late"), o.rows[0]); assertEquals("In 4 days", o.rows[2][3]); assertEquals(4, o.rows.size)
    }
    @Test fun dueToday() { val o = run(mapOf("today" to "2026-12-20")); assertEquals("Due today", o.rows[2][3]); assertEquals("36,000", o.items[2].second); assertEquals("40,000", run(mapOf("today" to "2026-12-24")).items[2].second) }
    @Test fun oneDay() {
        // On 11 Dec the Ahmed Traders bill due 10 Dec is 1 day late; on 19 Dec Khan Dairy (due 20 Dec) is due in 1 day.
        assertEquals("1 day late", run(mapOf("today" to "2026-12-11")).rows[1][3])
        assertEquals("In 1 day", run(mapOf("today" to "2026-12-19")).rows[2][3])
    }
    @Test fun allPaid() { val o = run(mapOf("bills" to "A, 100, 100, 2026-01-01")); assertEquals("0", o.items[0].second); assertEquals("Nobody", o.items[3].second); assertEquals("0 on 0 bills", o.items[1].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBills("A, 100, 200, 2026-01-01") }
        assertThrows(InputError::class.java) { parseBills("A, 100, 50") }
        assertThrows(InputError::class.java) { parseBills("A, 0, 0, 2026-01-01") }
        assertThrows(InputError::class.java) { parseBills("") }
    }

    @Test fun groupedAmountsAreRead() {
        val b = parseBills("Ahmed Traders, 1,85,000, 50,000, 2026-12-10")[0]
        assertEquals(185000.0, b.amount, 0.0); assertEquals(50000.0, b.paid, 0.0)
    }
}
