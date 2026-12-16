package com.smallapps.decisionmaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    private val spec = buildSpec(Random(5))
    @Test fun weights() { val o = parseOptions("A\nB x3\nC×2"); assertEquals("B" to 3, o[1]); assertEquals("C" to 2, o[2]); assertEquals("A" to 1, o[0]) }
    @Test fun fair() { val o = parseOptions("A\nB x3"); val r = Random(1); val n = (1..4000).count { pick(o, r) == "B" }; assertTrue(n in 2800..3200) }
    @Test fun distinct() {
        val picks = spec.compute(spec.defaults() + ("n" to "3")).items[0].second.split(", "); assertEquals(3, picks.toSet().size)
        // Defaults weigh 1 + 1 + 2 + 1 = 5, so karahi has 40%.
        assertEquals(listOf("Karahi", "40%"), spec.compute(spec.defaults()).rows[2])
    }
    @Test fun shuffleAll() { val o = spec.compute(spec.defaults() + ("n" to "All, in random order")); assertEquals(setOf("Biryani", "Pizza", "Karahi", "Burgers"), o.items[0].second.split(", ").toSet()); assertEquals("Random order", o.items[0].first) }
    @Test fun namesAndRepeats() {
        // "Matrix 4" and "Xbox 360" are names, not weights; "Biryani" twice (any case) becomes one option with double weight.
        assertEquals(listOf("Matrix 4" to 1, "Xbox 360" to 1, "Box x2" to 1), parseOptions("Matrix 4\nXbox 360\nBox x2 x1"))
        val o = parseOptions("Biryani\nPizza\nbiryani")
        assertEquals(listOf("Biryani" to 2, "Pizza" to 1), o)
        // Shuffling all used to crash when a name was repeated; now each appears once. Biryani 2 of 3 = 67%.
        val all = spec.compute(mapOf("opts" to "Biryani\nPizza\nbiryani", "n" to "All, in random order"))
        assertEquals(setOf("Biryani", "Pizza"), all.items[0].second.split(", ").toSet()); assertEquals(listOf("Biryani", "67%"), all.rows[0])
    }
    @Test fun needsTwo() {
        assertThrows(InputError::class.java) { parseOptions("only one") }
        assertEquals("Add at least two different options, one per line.", assertThrows(InputError::class.java) { parseOptions("Tea\ntea") }.message)
        assertThrows(InputError::class.java) { parseOptions("A x0\nB") }
        assertThrows(InputError::class.java) { spec.compute(mapOf("opts" to "A\nB", "n" to "2")) }
    }
}
