package com.smallapps.randomnumberanddice

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    @Test fun dice() { val r = roll("Dice (1-6)", 500, 0, 0, false, Random(3)); assertTrue(r.all { it.toInt() in 1..6 }); assertEquals(6, r.toSet().size) }
    @Test fun uniqueRange() { val r = roll("Number in a range", 10, 1, 10, true, Random(1)); assertEquals((1..10).map { "$it" }.toSet(), r.toSet()); assertEquals(10, r.size) }
    @Test fun coin() { val r = roll("Coin", 1000, 0, 0, false, Random(4)); val h = r.count { it == "Heads" }; assertTrue(h in 430..570); assertEquals(setOf("Heads", "Tails"), r.toSet()) }
    @Test fun total() {
        val s = buildSpec(Random(2)); val o = s.compute(s.defaults()); assertEquals("Total", o.items[1].first)
        assertEquals(o.items[0].second.split("  ").sumOf { it.toInt() }.toString(), o.items[1].second)
        assertEquals("5", buildSpec(Random(2)).compute(mapOf("mode" to "Number in a range", "count" to "1", "lo" to "5", "hi" to "5", "unique" to "false")).items[0].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { roll("Number in a range", 11, 1, 10, true, Random(1)) }
        assertThrows(InputError::class.java) { roll("Number in a range", 1, 10, 1, false, Random(1)) }
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("mode" to "Number in a range", "count" to "2", "lo" to "1.5", "hi" to "9", "unique" to "false")) }
    }
}
