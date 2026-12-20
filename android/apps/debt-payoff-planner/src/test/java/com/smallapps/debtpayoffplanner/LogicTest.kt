package com.smallapps.debtpayoffplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun singleNoInterest() { val r = payoff(listOf(Debt("A", 1000.0, 0.0, 100.0)), 250.0, "Snowball"); assertEquals(4, r.months); assertEquals(0.0, r.interest, 1e-9) }
    @Test fun amortised() {
        // 1,000 at 1% a month paying 100: after 10 payments 1,000 x 1.01^10 - 100 x (1.01^10 - 1) / 0.01 = 58.40 left,
        // so month 11 pays 58.98 and the total interest is 58.98.
        val r = payoff(listOf(Debt("A", 1000.0, 12.0, 100.0)), 100.0, "Snowball"); assertEquals(11, r.months); assertEquals(58.98, r.interest, 0.01)
    }
    @Test fun snowballOrder() { val r = payoff(parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50"), 600.0, "Snowball"); assertEquals("Small", r.order[0].first); assertEquals("Big", payoff(parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50"), 600.0, "Avalanche (highest rate first)").order[0].first) }
    @Test fun avalancheCheaper() { val d = parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50"); assertTrue(payoff(d, 600.0, "Avalanche (highest rate first)").interest <= payoff(d, 600.0, "Snowball").interest) }
    @Test fun screen() { val o = spec.compute(spec.defaults()); assertEquals(3, o.rows.size); assertEquals("Friend", o.rows[0][0]); assertTrue(o.items[0].second.endsWith("months")) }
    @Test fun duplicateNamesBothListed() {
        val r = payoff(parseDebts("Loan, 100, 0, 50\nLoan, 200, 0, 50"), 100.0, "Snowball")
        assertEquals(2, r.order.size); assertEquals(listOf("Loan", "Loan"), r.order.map { it.first })
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { payoff(parseDebts("A, 1000, 10, 100"), 50.0, "Snowball") }
        assertThrows(InputError::class.java) { parseDebts("A, 1000") }
        assertThrows(InputError::class.java) { payoff(parseDebts("A, 1000000, 36, 10"), 10.0, "Snowball") }
    }
}
