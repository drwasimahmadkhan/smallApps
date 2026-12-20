package com.smallapps.loanemicalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    // Standard textbook cases: 1,000 at 12% for 12 months = 88.85 a month; 500,000 at 18% for 36 months = 18,076.20.
    @Test fun knownEmi() { assertEquals(88.8487886, emi(1000.0, 12.0, 12), 1e-6); assertEquals(18076.1978, emi(500000.0, 18.0, 36), 1e-4) }
    @Test fun zeroAndTinyInterest() {
        assertEquals(100.0, emi(1200.0, 0.0, 12), 1e-12); assertEquals(0.0, schedule(1200.0, 0.0, 12).sumOf { it.interest }, 1e-9)
        // A rate of 0.000001% is next to nothing: the EMI must be P / n to many digits, not thrown off by rounding.
        assertEquals(100.0, emi(1200.0, 1e-6, 12), 1e-6)
    }
    @Test fun scheduleEndsAtZero() {
        val rows = schedule(500000.0, 18.0, 36)
        assertEquals(0.0, rows.last().balance, 1e-6); assertEquals(500000.0, rows.sumOf { it.principal }, 1e-6)
        // Month 1: 500,000 x 1.5% = 7,500 interest, so 18,076.20 - 7,500 = 10,576.20 goes to principal.
        assertEquals(7500.0, rows[0].interest, 1e-9); assertEquals(10576.1978, rows[0].principal, 1e-4)
    }
    @Test fun defaults() {
        // 1,000,000 at 1% a month for 60 months: EMI = P r (1+r)^n / ((1+r)^n - 1) = 22,244.45; interest 60 x EMI - P = 334,666.86.
        val o = spec.compute(spec.defaults())
        assertEquals("22,244.45", o.items[0].second); assertEquals("334,666.86", o.items[1].second); assertEquals("1,334,666.86", o.items[2].second)
        assertEquals("60", o.items[3].second); assertEquals("33.47%", o.items[4].second); assertEquals(60, o.rows.size)
        assertEquals(listOf("1", "22,244.45", "12,244.45", "10,000.00", "987,755.55"), o.rows[0])
        assertEquals("18", run(mapOf("tenure" to "1.5")).items[3].second)
        assertEquals("24", run(mapOf("tenure" to "24", "unit" to "Months")).items[3].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("tenure" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("tenure" to "100")) }
        assertThrows(InputError::class.java) { run(mapOf("tenure" to "12.5", "unit" to "Months")) }
        assertThrows(InputError::class.java) { run(mapOf("tenure" to "0.01")) }
        assertThrows(InputError::class.java) { run(mapOf("rate" to "-1")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("amount" to "1e15")) }
        assertTrue(e.message!!.contains("at most"))
    }
}
