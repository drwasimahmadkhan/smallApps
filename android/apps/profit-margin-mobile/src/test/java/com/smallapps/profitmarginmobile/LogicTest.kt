package com.smallapps.profitmarginmobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun margin() = assertEquals(1000.0, priceForMargin(750.0, 25.0), 1e-9)
    @Test fun markup() = assertEquals(1000.0, priceForMarkup(800.0, 25.0), 1e-9)
    @Test fun fromPrice() { val s = buildSpec(); val o = s.compute(s.defaults()); assertEquals("20.00%", o.items[2].second); assertEquals("25.00%", o.items[3].second) }
    @Test fun badMargin() { assertThrows(InputError::class.java) { priceForMargin(10.0, 100.0) } }
}
