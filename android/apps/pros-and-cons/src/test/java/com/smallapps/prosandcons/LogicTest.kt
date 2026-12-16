package com.smallapps.prosandcons

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun parse() { assertEquals(listOf("Salary" to 4, "Fun" to 1), parseItems("Salary 4\nFun", 1)); assertEquals(-2, parseItems("Commute 2", -1)[0].second) }
    @Test fun verdict() { val s = buildSpec(); val o = s.compute(s.defaults()); assertEquals("Leaning yes", o.items[0].second); assertEquals("8", o.items[1].second) }
    @Test fun badWeight() { assertThrows(InputError::class.java) { parseItems("Thing 9", 1) } }
}
