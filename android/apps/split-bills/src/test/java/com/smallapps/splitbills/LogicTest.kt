package com.smallapps.splitbills

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun even() { val p = listOf("A", "B"); val (net, mv) = settle(p, parseExpenses("A paid 100", p)); assertEquals(50.0, net["A"]!!, 1e-9); assertEquals(Triple("B", "A", 50.0), mv.single()) }
    @Test fun sharedSubset() {
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals(listOf(listOf("Usman", "Ali", "1,100.00"), listOf("Sara", "Ali", "500.00")), o.rows)
    }
    @Test fun unknownName() { assertThrows(InputError::class.java) { parseExpenses("Zed paid 10", listOf("A", "B")) } }
    @Test fun withFor() { val p = listOf("A", "B", "C"); assertEquals(listOf("A", "C"), parseExpenses("b paid 1,500 for food: a, c", p)[0].among) }
}
