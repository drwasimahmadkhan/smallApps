package com.smallapps.debtpayoffplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun singleNoInterest() { val r = payoff(listOf(Debt("A", 1000.0, 0.0, 100.0)), 250.0, "Snowball"); assertEquals(4, r.months); assertEquals(0.0, r.interest, 1e-9) }
    @Test fun snowballOrder() { val r = payoff(parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50"), 600.0, "Snowball"); assertEquals("Small", r.order[0].first) }
    @Test fun avalancheCheaper() { val d = parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50"); assertTrue(payoff(d, 600.0, "Avalanche (highest rate first)").interest <= payoff(d, 600.0, "Snowball").interest) }
    @Test fun budgetTooLow() { assertThrows(InputError::class.java) { payoff(parseDebts("A, 1000, 10, 100"), 50.0, "Snowball") } }
    @Test fun badLine() { assertThrows(InputError::class.java) { parseDebts("A, 1000") } }
}
