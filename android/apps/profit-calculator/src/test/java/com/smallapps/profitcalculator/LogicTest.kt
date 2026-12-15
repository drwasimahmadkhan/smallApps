package com.smallapps.profitcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun marginMarkup() { val p = profit(800.0, 1000.0); assertEquals(20.0, p.margin, 1e-9); assertEquals(25.0, p.markup, 1e-9) }
    @Test fun target() = assertEquals(1000.0, priceForMargin(800.0, 20.0), 1e-9)
    @Test fun loss() { val s = buildSpec(); assertEquals("Total loss", s.compute(s.defaults() + ("price" to "500")).items[0].first) }
    @Test fun bad() { assertThrows(InputError::class.java) { priceForMargin(1.0, 100.0) } }
}
