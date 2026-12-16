package com.smallapps.decisionmaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    @Test fun weights() { val o = parseOptions("A\nB x3"); assertEquals("B" to 3, o[1]) }
    @Test fun fair() { val o = parseOptions("A\nB x3"); val r = Random(1); val n = (1..4000).count { pick(o, r) == "B" }; assertTrue(n in 2800..3200) }
    @Test fun distinct() { val s = buildSpec(Random(5)); val picks = s.compute(s.defaults() + ("n" to "3")).items[0].second.split(", "); assertEquals(3, picks.toSet().size) }
    @Test fun needsTwo() { assertThrows(InputError::class.java) { parseOptions("only one") } }
}
