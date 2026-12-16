package com.smallapps.walletbalancetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Cash 12,000 + 20,000 - 6,500 = 25,500; Bank 85,000 - 20,000 + 150,000 - 5,000 = 210,000; JazzCash 1,300; Easypaisa 200.
        val o = spec.compute(spec.defaults())
        assertEquals("237,000", o.items[0].second); assertEquals("150,000", o.items[1].second); assertEquals("14,500", o.items[2].second)
        assertEquals(listOf("Cash", "25,500", "11%"), o.rows[0]); assertEquals("210,000", o.rows[1][1]); assertEquals("1,300", o.rows[2][1]); assertEquals("200", o.rows[3][1])
    }
    @Test fun negative() { assertEquals("Below zero" to "Cash", spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash, -300")).items[3]) }
    @Test fun creditCardOpening() { assertEquals("400", spec.compute(mapOf("accounts" to "Bank, 1000\nCard, -600", "moves" to "")).items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Wallet, -5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash, 5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash > cash, 5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "", "moves" to "")) }
    }
}
