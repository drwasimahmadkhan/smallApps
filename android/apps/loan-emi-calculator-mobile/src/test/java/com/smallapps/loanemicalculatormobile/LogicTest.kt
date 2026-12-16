package com.smallapps.loanemicalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun knownEmi() { assertEquals(88.8487886, emi(1000.0, 12.0, 12), 1e-6); assertEquals(18076.1978, emi(500000.0, 18.0, 36), 1e-4) }
    @Test fun zeroInterest() { assertEquals(100.0, emi(1200.0, 0.0, 12), 1e-12); assertEquals(0.0, schedule(1200.0, 0.0, 12).sumOf { it.interest }, 1e-9) }
    @Test fun scheduleEndsAtZero() {
        val rows = schedule(500000.0, 18.0, 36)
        assertEquals(0.0, rows.last().balance, 1e-6); assertEquals(500000.0, rows.sumOf { it.principal }, 1e-6); assertEquals(7500.0, rows[0].interest, 1e-9)
    }
    @Test fun defaults() {
        // 1,000,000 at 1% a month for 60 months: EMI = P r (1+r)^n / ((1+r)^n - 1) = 22,244.45; interest 60 x EMI - P = 334,666.86.
        val o = spec.compute(spec.defaults())
        assertEquals("22,244.45", o.items[0].second); assertEquals("334,666.86", o.items[1].second); assertEquals("1,334,666.86", o.items[2].second); assertEquals(60, o.rows.size)
        assertEquals("18", spec.compute(spec.defaults() + mapOf("tenure" to "1.5")).items[3].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tenure" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tenure" to "100")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rate" to "-1")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("amount" to "1e15")) }
    }
}
