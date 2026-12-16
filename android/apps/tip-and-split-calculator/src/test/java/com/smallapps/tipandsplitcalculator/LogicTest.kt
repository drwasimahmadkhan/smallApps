package com.smallapps.tipandsplitcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("5,335.00", o.items[0].second); assertEquals("1,340.00", o.items[1].second); assertEquals("25.00", o.items[3].second)
    }
    @Test fun noRounding() { val s = buildSpec(); assertEquals("1,333.75", s.compute(s.defaults() + ("round" to "No rounding")).items[1].second) }
    @Test fun exactStaysSame() { val s = buildSpec(); assertEquals("250.00", s.compute(mapOf("bill" to "1000", "tax" to "0", "tip" to "0", "people" to "4", "round" to "10")).items[1].second) }
    @Test fun zeroPeople() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("people" to "0")) } }
}
