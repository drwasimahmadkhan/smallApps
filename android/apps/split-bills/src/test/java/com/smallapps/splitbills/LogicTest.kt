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

    @Test fun rupeesAndSettled() {
        // Hira paid 2,400 for 4 (600 each), Omar paid 600 for Hira and Omar (300 each).
        // Hira +2,400 - 600 - 300 = +1,500; Omar +600 - 600 - 300 = -300; Zain -600; Bina -600. Total 3,000.
        val p = listOf("Hira", "Omar", "Zain", "Bina")
        val (net, mv) = settle(p, parseExpenses("Hira paid Rs. 2,400 for lunch\n\nomar paid 600 rupees for chai: Hira, Omar", p))
        assertEquals(1500.0, net["Hira"]!!, 1e-9); assertEquals(-300.0, net["Omar"]!!, 1e-9)
        assertEquals(1500.0, mv.filter { it.second == "Hira" }.sumOf { it.third }, 1e-9); assertEquals(3, mv.size)
        // Someone who paid exactly their share shows as settled, not "gets back 0.00".
        val s = buildSpec(); val o = s.compute(mapOf("people" to "A, B", "exp" to "A paid 100: A\nB paid 100: B"))
        assertEquals("A: settled\nB: settled", o.text); assertEquals("0", o.items[1].second)
        assertEquals("Line 3: \"Zed\" is not in the people list.", assertThrows(InputError::class.java) { parseExpenses("A paid 5\n\nZed paid 10", listOf("A", "B")) }.message)
    }
}
