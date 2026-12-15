package com.smallapps.tipcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun split() = assertEquals(275.0, tip(1000.0, 10.0, 4, 0.0).each, 1e-9)
    @Test fun roundUp() = assertEquals(370.0, tip(1000.0, 10.0, 3, 10.0).each, 1e-9)
    @Test fun badPeople() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("people" to "0")) } }
}
