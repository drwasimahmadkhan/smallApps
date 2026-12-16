package com.smallapps.shoppingpricecompare

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun multipack() = assertEquals(1200.0, parseOffers("A, 100, 3x400\nB, 1, 1")[0].qty, 1e-9)
    @Test fun best() { val s = buildSpec(); val o = s.compute(s.defaults()); assertEquals("Large pack", o.items[0].second); assertEquals("420.00", o.items[1].second) }
    @Test fun needsTwo() { assertThrows(InputError::class.java) { parseOffers("A, 100, 1") } }
}
