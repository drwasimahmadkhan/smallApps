package com.smallapps.currencyconvertermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun usdToPkr() {
        val o = spec.compute(spec.defaults())
        assertEquals("In PKR" to "28,000", o.items[0]); assertEquals("In AED" to "367.25", o.items[1]); assertEquals(listOf("EUR", "92.0000"), o.rows[4])
    }
    @Test fun cross() {
        assertEquals(1.0, convert(3.75, "SAR", parseRates("SAR 3.75\nAED 3.6725", "USD"))["USD"]!!, 1e-12)
        // 28,000 PKR / 280 = 100 USD; 100 x 3.75 = 375 SAR.
        val o = spec.compute(spec.defaults() + mapOf("amount" to "28000", "from" to "pkr"))
        assertEquals("In USD" to "100", o.items[0]); assertEquals(listOf("SAR", "375.0000"), o.rows[3])
    }
    @Test fun missingRate() { assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("from" to "JPY")) } }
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
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("amount" to "-1")) }
    }
}
