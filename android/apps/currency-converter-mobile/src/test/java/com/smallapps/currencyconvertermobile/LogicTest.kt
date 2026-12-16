package com.smallapps.currencyconvertermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun usdToPkr() { val s = buildSpec(); assertEquals("In PKR" to "28,000", s.compute(s.defaults()).items[0]) }
    @Test fun cross() = assertEquals(1.0, convert(3.75, "SAR", parseRates("SAR 3.75\nAED 3.6725", "USD"))["USD"]!!, 1e-12)
    @Test fun missingRate() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("from" to "JPY")) } }
    @Test fun badLine() { assertThrows(InputError::class.java) { parseRates("PKR", "USD") } }
}
