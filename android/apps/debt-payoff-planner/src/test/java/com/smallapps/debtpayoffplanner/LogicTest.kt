package com.smallapps.debtpayoffplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun singleNoInterest() { val r = payoff(listOf(Debt("A", 1000.0, 0.0, 100.0)), 250.0, SNOWBALL); assertEquals(4, r.months); assertEquals(0.0, r.interest, 1e-9) }
    @Test fun amortised() {
        // 1,000 at 1% a month paying 100: after 10 payments 1,000 x 1.01^10 - 100 x (1.01^10 - 1) / 0.01 = 58.40 left,
        // so month 11 pays 58.98 and the total interest is 58.98.
        val r = payoff(listOf(Debt("A", 1000.0, 12.0, 100.0)), 100.0, SNOWBALL); assertEquals(11, r.months); assertEquals(58.98, r.interest, 0.01)
    }
    @Test fun twoDebtsByHand() {
        // Card 10,000 at 24% (2% a month), min 1,000; Friend 3,000 at 0%, min 500; budget 2,000.
        // Snowball: Friend gets 500 + 500 extra a month and is clear in month 3; the card's interest is
        // 200 + 184 + 167.68 + 151.03 + 114.05 + 76.34 + 37.86 = 930.97 and it is clear in month 7.
        // Avalanche: the card gets the extra 500 first: 200 + 174 + 147.48 + 120.43 + 92.84 + 64.69 + 35.99 = 835.43.
        val text = "Card, 10,000, 24%, 1,000\nFriend, 3000, 0, 500"
        val o = spec.compute(mapOf("debts" to text, "budget" to "2000", "method" to SNOWBALL))
        assertEquals("7 months", o.items[0].second); assertEquals("930.97", o.items[1].second); assertEquals("13,930.97", o.items[2].second)
        assertEquals("Interest if you use avalanche instead" to "835.43 (saves 95.54)", o.items[3])
        assertEquals(listOf("Friend", "Month 3", "0.00"), o.rows[0]); assertEquals(listOf("Card", "Month 7", "930.97"), o.rows[1])
        val a = spec.compute(mapOf("debts" to text, "budget" to "2000", "method" to AVALANCHE))
        assertEquals("835.43", a.items[1].second); assertEquals("Interest if you use snowball instead" to "930.97 (costs 95.54 more)", a.items[3])
        assertEquals(listOf("Friend", "Month 6", "0.00"), a.rows[0])
    }
    @Test fun orderAndDuplicates() {
        val d = parseDebts("Big, 5000, 30, 100\nSmall, 500, 5, 50")
        assertEquals("Small", payoff(d, 600.0, SNOWBALL).order[0].name); assertEquals("Big", payoff(d, 600.0, AVALANCHE).order[0].name)
        assertTrue(payoff(d, 600.0, AVALANCHE).interest <= payoff(d, 600.0, SNOWBALL).interest)
        // Two debts with the same name are both listed.
        assertEquals(2, payoff(parseDebts("Loan, 100, 0, 50\nLoan, 200, 0, 50"), 100.0, SNOWBALL).order.size)
    }
    @Test fun durations() { assertEquals("1 year", duration(12)); assertEquals("2 years 1 month", duration(25)); assertEquals("0 months", duration(0)) }
    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { payoff(parseDebts("A, 1000, 10, 100"), 50.0, SNOWBALL) }
        assertTrue(e.message!!.contains("less than the minimum"))
        assertThrows(InputError::class.java) { parseDebts("A, 1000") }
        assertThrows(InputError::class.java) { parseDebts("A, 1000, 150, 10") }
        assertThrows(InputError::class.java) { parseDebts("A, 10,00, 10, 10") }
        assertThrows(InputError::class.java) { payoff(parseDebts("A, 1000000, 36, 10"), 10.0, SNOWBALL) }
    }
}
