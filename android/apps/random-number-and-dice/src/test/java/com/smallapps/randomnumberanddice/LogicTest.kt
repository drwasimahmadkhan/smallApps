package com.smallapps.randomnumberanddice

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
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
        val faces = o.items[0].second.split("  ").map { it.toInt() }
        assertEquals(faces.sum().toString(), o.items[1].second)
        assertTrue(o.items[2].second.contains("×"))
        val one = buildSpec(Random(2)).compute(mapOf("mode" to "Number in a range", "count" to "1", "lo" to "5", "hi" to "5", "unique" to "false", "roll" to "1"))
        assertEquals("5", one.items[0].second); assertEquals("1 in 1", one.items[1].second)
        // 1 to 100 gives each number a 1 in 100 chance.
        assertEquals("1 in 100", buildSpec(Random(2)).compute(mapOf("mode" to "Number in a range", "count" to "1", "lo" to "1", "hi" to "100", "unique" to "true", "roll" to "1")).items[1].second)
    }
    @Test fun rollAgainAndIgnoredRange() {
        // The same spec keeps drawing: two computes in a row (as when the roll number changes) give new rolls.
        val s = buildSpec(Random(7)); val m = s.defaults() + ("count" to "10")
        assertNotEquals(s.compute(m).items[0].second, s.compute(m + ("roll" to "2")).items[0].second)
        // A bad range is ignored when rolling dice or a coin.
        assertEquals(2, buildSpec(Random(1)).compute(mapOf("mode" to "Coin", "count" to "2", "lo" to "", "hi" to "x", "unique" to "true", "roll" to "1")).items.size)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { roll("Number in a range", 11, 1, 10, true, Random(1)) }
        assertThrows(InputError::class.java) { roll("Number in a range", 1, 10, 1, false, Random(1)) }
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("mode" to "Number in a range", "count" to "2", "lo" to "1.5", "hi" to "9", "unique" to "false", "roll" to "1")) }
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("mode" to "Coin", "count" to "0", "roll" to "1")) }
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("mode" to "Coin", "count" to "2", "roll" to "abc")) }
    }
}
