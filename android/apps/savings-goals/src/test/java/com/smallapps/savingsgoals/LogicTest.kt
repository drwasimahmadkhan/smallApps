package com.smallapps.savingsgoals

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-01") + m) }
    @Test fun totals() {
        // Saved 40,000 + 120,000 + 50,000; still needed 110,000 + 180,000 + 400,000; laptop 40/150 = 27%.
        val o = run(); assertEquals("210,000", o.items[0].second); assertEquals("690,000", o.items[1].second); assertEquals("27%", o.rows[0][1]); assertEquals("110,000", o.rows[0][2])
    }
    @Test fun perMonth() {
        // 365 days / 30.4375 = 11.99 months -> 120,000 / 11.99 = 10,007.
        val o = run(mapOf("goals" to "Bike, 120000, 0, 2027-12-01")); assertEquals("10,007", o.rows[0][4]); assertEquals("12.0", o.rows[0][3]); assertEquals("10,007", o.items[2].second)
    }
    @Test fun doneAndPassed() {
        assertEquals("Date passed", run(mapOf("goals" to "X, 100, 0, 2026-01-01")).rows[0][4])
        val o = run(mapOf("goals" to "Y, 100, 150, 2027-01-01")); assertEquals("Done", o.rows[0][4]); assertEquals("100%", o.rows[0][1])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseGoals("Laptop, 1000") }
        assertThrows(InputError::class.java) { parseGoals("Laptop, 0, 0, 2027-01-01") }
        assertThrows(InputError::class.java) { parseGoals("") }
    }

    @Test fun groupedAmountsAreRead() {
        val g = parseGoals("Car, 25,00,000, 4,50,000, 2028-06-30")[0]
        assertEquals(2500000.0, g.target, 0.0); assertEquals(450000.0, g.saved, 0.0)
    }

    @Test fun dueTodayAndNearlyThere() {
        // Due today (1 Dec) with 20,000 left: save it now, not "Date passed". 99,600 of 100,000 is 99.6%, shown as 99% because 400 is left.
        val o = run(mapOf("goals" to "Fees, 50000, 30000, 2026-12-01\nPhone, 100000, 99600, 2027-03-01\nOld, 1000, 0, 2026-11-30"))
        assertEquals(listOf("Fees", "60%", "20,000", "0", "20,000"), o.rows[0])
        // Phone: 90 days = 2.96 months, so 400 / 2.96 = 135.
        assertEquals(listOf("Phone", "99%", "400", "3.0", "135"), o.rows[1])
        assertEquals("Date passed", o.rows[2][4]); assertEquals("20,135", o.items[2].second)
        assertTrue(o.note.startsWith("Not in the monthly total because the date has passed: Old."))
        assertEquals("Line 2: write name, target, saved so far, YYYY-MM-DD.", assertThrows(InputError::class.java) { parseGoals("A, 1, 0, 2027-01-01\nB, 100") }.message)
    }
}
