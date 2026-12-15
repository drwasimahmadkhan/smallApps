package com.smallapps.petrolcostsplitter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun withDriver() { val s = split(120.0, 12.0, 250.0, 100.0, 3, true); assertEquals(10.0, s.litres, 1e-9); assertEquals(650.0, s.each, 1e-9) }
    @Test fun passengersOnly() = assertEquals(1300.0, split(120.0, 12.0, 250.0, 100.0, 2, false).each, 1e-9)
    @Test fun nobody() { assertThrows(InputError::class.java) { split(1.0, 1.0, 1.0, 0.0, 0, false) } }
}
