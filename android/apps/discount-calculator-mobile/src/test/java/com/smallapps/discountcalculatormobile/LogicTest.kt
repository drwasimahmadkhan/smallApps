package com.smallapps.discountcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun stacked() { val d = discount(100.0, listOf(20.0, 10.0)); assertEquals(72.0, d.finalPrice, 1e-9); assertEquals(28.0, d.effectivePct, 1e-9) }
    @Test fun parse() = assertEquals(listOf(20.0, 10.0, 5.0), parseDiscounts("20% + 10, 5"))
    @Test fun over100() { assertThrows(InputError::class.java) { parseDiscounts("120") }; assertThrows(InputError::class.java) { parseDiscounts("") } }
}
