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
}
