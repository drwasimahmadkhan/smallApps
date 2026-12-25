package com.smallapps.currencyconvertermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun usdToPkr() {
        // 100 USD at 280 = 28,000 PKR; x 3.6725 = 367.25 AED; x 3.75 = 375 SAR.
        val o = spec.compute(spec.defaults())
        assertEquals("In PKR" to "28,000", o.items[0]); assertEquals("In AED" to "367.25", o.items[1]); assertEquals("In SAR" to "375", o.items[2])
        assertEquals(listOf("EUR", "92", "0.92"), o.rows[4]); assertEquals(listOf("USD", "100", "1"), o.rows[0])
    }
    @Test fun cross() {
        assertEquals(1.0, convert(3.75, "SAR", parseRates("SAR 3.75\nAED 3.6725", "USD"))["USD"]!!, 1e-12)
        // 28,000 PKR / 280 = 100 USD; 100 x 3.75 = 375 SAR. 1 PKR = 3.75 / 280 = 0.0133929 SAR.
        val o = spec.compute(spec.defaults() + mapOf("amount" to "28,000", "from" to "pkr"))
        assertEquals("In USD" to "100", o.items[0]); assertEquals(listOf("SAR", "375", "0.013393"), o.rows[3])
        assertEquals("1 PKR =", o.columns[2])
    }
    @Test fun baseLineAndOtherBase() {
        // Rates given per 1 AED (76.25 PKR); a line for the base itself at 1 is accepted. 2 AED x 76.25 = 152.5 PKR.
        val o = spec.compute(mapOf("amount" to "2", "from" to "aed", "base" to "AED", "rates" to "AED 1\nPKR 76.25"))
        assertEquals("In PKR" to "152.5", o.items[0]); assertEquals(1, o.items.size)
    }
    @Test fun missingRate() {
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("from" to "JPY")) }
        assertTrue(e.message!!.contains("No rate for JPY"))
    }
    @Test fun duplicateRateRejected() {
        val e = assertThrows(InputError::class.java) { parseRates("PKR 280\npkr 281", "USD") }
        assertEquals("Rate line 2: PKR is listed twice. Keep one rate for it.", e.message)
        // The base currency listed once at rate 1 is harmless, not a duplicate.
        assertEquals(2, parseRates("USD 1\nPKR 280", "USD").size)
    }
    @Test fun badLine() {
        assertThrows(InputError::class.java) { parseRates("PKR", "USD") }
        assertThrows(InputError::class.java) { parseRates("USD 1.1", "USD") }
        assertThrows(InputError::class.java) { parseRates("PKR -280", "USD") }
        assertThrows(InputError::class.java) { parseRates("PKR 280\nPKR 281", "USD") }
        assertThrows(InputError::class.java) { parseRates("P1R 280", "USD") }
        assertThrows(InputError::class.java) { parseRates("PKR 0.0000001", "USD") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("amount" to "-1")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("amount" to "1,00")) }
    }
}
