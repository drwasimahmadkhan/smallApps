package com.smallapps.billreminders

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() {
        // Unpaid 8,500 + 2,400 + 900 + 1,500 = 13,300; mobile (14 Dec) is overdue; gas (18 Dec) and electricity (22 Dec) fall within 7 days.
        val o = run()
        assertEquals("4 bills, Rs 13,300", o.items[0].second); assertEquals("Mobile postpaid", o.items[1].second); assertEquals("Rs 1,500", o.items[2].second)
        assertEquals("Rs 10,900", o.items[3].second); assertEquals("Gas, Friday, 18 December 2026", o.items[4].second)
    }
    @Test fun rows() {
        val o = run(); assertEquals(listOf("Internet", "2026-12-10", "Paid, next bill about 2027-01-10", "Rs 3,000"), o.rows[0])
        assertEquals("2 days late", o.rows[1][2]); assertEquals("in 2 days", o.rows[2][2])
        val one = run(mapOf("bills" to "Gas, 2026-12-15, 100\nWater, 2026-12-17, 200\nPhone, 2026-12-16"))
        assertEquals(listOf("1 day late", "Due today", "Due tomorrow"), one.rows.map { it[2] }); assertEquals("", one.rows[1][3])
        assertEquals("2 bills, Rs 300", run(mapOf("bills" to "Gas, 2026-12-15, 100\nWater, 2026-12-17, 200")).items[0].second)
    }
    @Test fun allPaid() { val o = run(mapOf("bills" to "Gas, 2026-12-18, paid")); assertEquals("0 bills, Rs 0", o.items[0].second); assertEquals("Nothing ahead", o.items[4].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBills("Gas") }
        assertThrows(InputError::class.java) { parseBills("Gas, 2026-12-32, 100") }
        assertThrows(InputError::class.java) { parseBills("Gas, 2026-12-30, -100") }
        assertThrows(InputError::class.java) { parseBills("Electricity, 2026-12-22, 8,50") } // badly grouped amount
        assertThrows(InputError::class.java) { run(mapOf("bills" to "Gas, 2062-12-18, 100")) }
        val e = assertThrows(InputError::class.java) { parseBills("") }
        assertEquals("Add at least one bill.", e.message)
    }

    @Test fun groupedAmountsAreRead() {
        // Before the shared Rows.fields, "8,500" split into 8 and 500 and the line was refused.
        assertEquals(8500.0, parseBills("Electricity, 2026-12-22, 8,500")[0].amount!!, 0.0)
        val b = parseBills("Rent, 2026-12-01, 1,25,000, paid")[0]
        assertEquals(125000.0, b.amount!!, 0.0); assertTrue(b.paid)
    }
}
