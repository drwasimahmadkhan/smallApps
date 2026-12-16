package com.smallapps.roadtripsplitter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun byDistance() { val s = shares(listOf(Rider("A", 100.0), Rider("B", 50.0)), 2.0, 150.0, 20.0); assertEquals(310.0, s[0].second, 1e-9); assertEquals(160.0, s[1].second, 1e-9) }
    @Test fun total() { val s = buildSpec(); val o = s.compute(s.defaults()); val sum = o.rows.sumOf { it[1].replace(",", "").toDouble() }; assertEquals(o.items[0].second.replace(",", "").toDouble(), sum, 2.0) }
    @Test fun one() { assertThrows(InputError::class.java) { parseRiders("Ali, 100") } }
}
