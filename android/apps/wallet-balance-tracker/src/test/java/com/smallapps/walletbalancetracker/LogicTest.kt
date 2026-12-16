package com.smallapps.walletbalancetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("237,000", o.items[0].second); assertEquals("150,000", o.items[1].second); assertEquals("14,500", o.items[2].second)
        assertEquals(listOf("Cash", "25,500", "11%"), o.rows[0]); assertEquals("210,000", o.rows[1][1]); assertEquals("200", o.rows[3][1])
    }
    @Test fun negative() = assertEquals("Below zero" to "Cash", buildSpec().compute(mapOf("accounts" to "Cash, 100", "moves" to "Cash, -300")).items[3])
    @Test fun unknown() { assertThrows(InputError::class.java) { buildSpec().compute(mapOf("accounts" to "Cash, 100", "moves" to "Wallet, -5")) } }
}
