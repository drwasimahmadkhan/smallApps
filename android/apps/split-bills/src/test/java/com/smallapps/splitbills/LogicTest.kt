package com.smallapps.splitbills

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun even() { val p = listOf("A", "B"); val (net, mv) = settle(p, parseExpenses("A paid 100", p)); assertEquals(50.0, net["A"]!!, 1e-9); assertEquals(Triple("B", "A", 50.0), mv.single()) }
    @Test fun sharedSubset() {
        // Ali +3,000 - 1,000 - 400 = +1,600; Sara +1,200 - 1,000 - 400 - 300 = -500; Usman +600 - 1,000 - 400 - 300 = -1,100.
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals(listOf(listOf("Usman", "Ali", "1,100.00"), listOf("Sara", "Ali", "500.00")), o.rows)
        assertEquals("4,800.00", o.items[0].second); assertEquals("Ali (3,000.00)", o.items[2].second); assertTrue(o.text!!.contains("Ali: gets back 1,600.00"))
    }
    @Test fun thirds() { val p = listOf("A", "B", "C"); val (_, mv) = settle(p, parseExpenses("A paid 100", p)); assertEquals(2, mv.size); assertEquals(66.67, mv.sumOf { it.third }, 0.01) }
    @Test fun withFor() { val p = listOf("A", "B", "C"); assertEquals(listOf("A", "C"), parseExpenses("b paid 1,500 for food: a, c", p)[0].among) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseExpenses("Zed paid 10", listOf("A", "B")) }
        assertThrows(InputError::class.java) { parseExpenses("A paid 0", listOf("A", "B")) }
        val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("people" to "Ali")) }
    }
}
