package com.smallapps.randomnumberanddice

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    @Test fun dice() { val r = roll("Dice (1-6)", 500, 0, 0, false, Random(3)); assertTrue(r.all { it.toInt() in 1..6 }); assertEquals(6, r.toSet().size) }
    @Test fun uniqueRange() { val r = roll("Number in a range", 10, 1, 10, true, Random(1)); assertEquals((1..10).map { "$it" }.toSet(), r.toSet()) }
    @Test fun tooMany() { assertThrows(InputError::class.java) { roll("Number in a range", 11, 1, 10, true, Random(1)) } }
    @Test fun total() { val s = buildSpec(Random(2)); assertEquals("Total", s.compute(s.defaults()).items[1].first) }
}
