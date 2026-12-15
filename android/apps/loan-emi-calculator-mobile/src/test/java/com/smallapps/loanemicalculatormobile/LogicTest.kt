package com.smallapps.loanemicalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    @Test fun knownEmi() = assertEquals(88.8487886, emi(1000.0, 12.0, 12), 1e-6)
    @Test fun zeroInterest() = assertEquals(100.0, emi(1200.0, 0.0, 12), 1e-12)
    @Test fun scheduleEndsAtZero() {
        val rows = schedule(500000.0, 18.0, 36)
        assertEquals(0.0, rows.last().balance, 1e-6)
        assertEquals(500000.0, rows.sumOf { it.principal }, 1e-6)
    }
    @Test fun spec() {
        val s = buildSpec()
        assertEquals(60, s.compute(s.defaults()).rows.size)
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("tenure" to "0")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("tenure" to "100")) }
    }
}
