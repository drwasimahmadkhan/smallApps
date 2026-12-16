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
    @Test fun lowWarning() {
        // Defaults with a 2,000 warning: JazzCash 1,300 and Easypaisa 200 are below it.
        assertEquals("Below 2,000" to "JazzCash, Easypaisa", spec.compute(spec.defaults() + ("low" to "2000")).items[3])
        assertEquals(3, spec.compute(spec.defaults()).items.size)
    }
    @Test fun creditCardOpening() { assertEquals("400", spec.compute(mapOf("accounts" to "Bank, 1000\nCard, -600", "moves" to "")).items[0].second) }
    @Test fun thousandsCommas() {
        // Bank 85,000 - 20,000 = 65,000; Cash 1,000 + 20,000 - 1,500 = 19,500. Before the fix "20,000" was read as an account called "Bank > Cash, 20".
        val o = spec.compute(mapOf("accounts" to "Cash, 1,000\nBank, 85,000", "moves" to "Bank > Cash, 20,000\nCash, -1,500"))
        assertEquals("84,500", o.items[0].second); assertEquals("1,500", o.items[2].second)
        assertEquals(listOf("Cash", "19,500", "23%"), o.rows[0]); assertEquals("65,000", o.rows[1][1])
        assertEquals("Meezan, Savings" to "5000", splitAmount("Meezan, Savings, 5000"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseAccounts("Cash, 100\ncash, 200") }
        assertThrows(InputError::class.java) { parseAccounts("Cash, 12,00") }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash, -12,00")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Wallet, -5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash, 5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash > cash, 5")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("accounts" to "", "moves" to "")) }
    }
}
