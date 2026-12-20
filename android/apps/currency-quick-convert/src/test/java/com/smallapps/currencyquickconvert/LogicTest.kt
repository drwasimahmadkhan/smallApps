package com.smallapps.currencyquickconvert

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun foreignToHome() {
        // 250 AED x 76.5 = 19,125 PKR; 4% on top = 765, so 19,890 PKR; 1 AED then costs 76.5 x 1.04 = 79.56; 1 / 76.5 = 0.01307.
        val o = run()
        assertEquals("250 AED is" to "19,125.00 PKR", o.items[0])
        assertEquals("19,890.00 PKR", o.items[1].second)
        assertEquals("765.00 PKR", o.items[2].second)
        assertEquals("1 AED = 79.56 PKR", o.items[3].second)
        assertEquals("1 PKR = 0.0131 AED", o.items[4].second)
        assertEquals(listOf("AED", "PKR", "PKR with charge"), o.columns)
        assertEquals(listOf("10", "765.00", "795.60"), o.rows[2])
        assertEquals(listOf("500", "38,250.00", "39,780.00"), o.rows[7])
    }

    @Test fun homeToForeign() {
        // 10,000 PKR / 76.5 = 130.72 AED; after the 4% charge 10,000 / 79.56 = 125.69 AED, so the charge costs 5.03 AED.
        val o = run(mapOf("dir" to TO_LOCAL, "amount" to "10000", "ladder" to "1000 5000"))
        assertEquals("10,000 PKR is" to "130.72 AED", o.items[0])
        assertEquals("125.69 AED", o.items[1].second); assertEquals("5.03 AED", o.items[2].second)
        assertEquals(listOf("1,000", "13.07", "12.57"), o.rows[0])
    }

    @Test fun noChargeAndLowerCase() {
        // Riyal at 74.9 with no charge: 37.5 SAR = 2,808.75 PKR either way.
        val o = run(mapOf("local" to "sar", "rate" to "74.9", "fee" to "0", "amount" to "37.5"))
        assertEquals("37.5 SAR is" to "2,808.75 PKR", o.items[0]); assertEquals("2,808.75 PKR", o.items[1].second); assertEquals("0.00 PKR", o.items[2].second)
        assertEquals("0 AED is" to "0.00 PKR", run(mapOf("amount" to "0")).items[0])
    }

    @Test fun smallRateAndGroupedAmount() {
        // Rial-sized rate: 1 IRR = 0.0066 PKR. 1,500,000 IRR x 0.0066 = 9,900 PKR; 1 / 0.0066 = 151.5152 IRR per PKR.
        val o = run(mapOf("local" to "IRR", "rate" to "0.0066", "fee" to "0", "amount" to "1,500,000"))
        assertEquals("1,500,000 IRR is" to "9,900.00 PKR", o.items[0])
        assertEquals("1 PKR = 151.5152 IRR", o.items[4].second)
    }

    @Test fun ladderAmounts() {
        assertEquals(listOf(1000.0, 5000.0), parseLadder("1,000 5,000"))
        assertEquals(listOf(1.0, 5.0, 10.0), parseLadder("1,5,10"))
        assertEquals(listOf(1250000.0, 1000000.0, 20.0), parseLadder("12,50,000; 1,000,000, 20"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("rate" to "0")) }
        // A rate so small that 1 / rate would be astronomically large is refused with the limit named.
        val tiny = assertThrows(InputError::class.java) { run(mapOf("rate" to "1e-300")) }
        assertEquals("Rate must be at least 0.00000001.", tiny.message)
        assertThrows(InputError::class.java) { run(mapOf("rate" to "1,5")) }
        assertThrows(InputError::class.java) { run(mapOf("rate" to "seventy")) }
        assertThrows(InputError::class.java) { run(mapOf("local" to "Dirham")) }
        assertThrows(InputError::class.java) { run(mapOf("local" to "pkr")) }
        assertThrows(InputError::class.java) { run(mapOf("fee" to "80")) }
        assertThrows(InputError::class.java) { run(mapOf("amount" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("ladder" to "1, ten")) }
        assertThrows(InputError::class.java) { run(mapOf("ladder" to "")) }
    }
}
