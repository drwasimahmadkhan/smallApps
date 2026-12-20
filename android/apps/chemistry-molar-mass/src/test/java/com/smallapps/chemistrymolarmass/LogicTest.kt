package com.smallapps.chemistrymolarmass

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Hand sums with IUPAC abridged weights: H2O = 2 x 1.008 + 15.999 = 18.015; NaCl = 22.990 + 35.45 = 58.44.
    @Test fun water() { assertEquals(18.015, molarMass(parseFormula("H2O")), 1e-9); assertEquals(58.44, molarMass(parseFormula("NaCl")), 1e-9) }
    // Ca(OH)2 = 40.078 + 2 x (15.999 + 1.008) = 74.092.
    @Test fun brackets() { assertEquals(mapOf("Ca" to 1, "O" to 2, "H" to 2), parseFormula("Ca(OH)2")); assertEquals(74.092, molarMass(parseFormula("Ca(OH)2")), 1e-9) }
    // CuSO4·5H2O = 63.546 + 32.06 + 9 x 15.999 + 10 x 1.008 = 249.677, whichever dot is typed.
    @Test fun hydrate() {
        assertEquals(249.677, molarMass(parseFormula("CuSO4·5H2O")), 1e-9); assertEquals(249.677, molarMass(parseFormula("CuSO4.5H2O")), 1e-9)
        assertEquals(249.677, molarMass(parseFormula(normalise("CuSO₄•5H₂O"))), 1e-9)
    }
    @Test fun nested() { assertEquals(mapOf("Fe" to 7, "C" to 18, "N" to 18), parseFormula("Fe4[Fe(CN)6]3")); assertEquals(106.42, molarMass(parseFormula("Pd")), 1e-9) }
    @Test fun screen() {
        // 9.0075 g of water / 18.015 g/mol = 0.5 mol = 0.5 x 6.02214076e23 = 3.011e23 molecules; H is 2.016 / 18.015 = 11.19%.
        // 2 mol of water weighs 2 x 18.015 = 36.03 g.
        val s = buildSpec(); val o = s.compute(mapOf("f" to " H₂O ", "g" to "9.0075", "mol" to "2"))
        assertEquals("18.015 g/mol", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("0.5", o.items[2].second)
        assertEquals("3.011 × 10²³", o.items[3].second); assertEquals("Grams to weigh for 2 mol" to "36.03 g", o.items[4])
        assertEquals(listOf("H", "2", "2.016", "11.19%"), o.rows[0]); assertEquals(2, s.compute(s.defaults()).items.size)
    }
    @Test fun errors() {
        assertThrows(InputError::class.java) { parseFormula("Xx2") }; assertThrows(InputError::class.java) { parseFormula("Ca(OH2") }
        assertThrows(InputError::class.java) { parseFormula("H99999999999") }; assertThrows(InputError::class.java) { parseFormula("((H1000)1000)1000") }
        assertThrows(InputError::class.java) { parseFormula("") }; assertThrows(InputError::class.java) { parseFormula("h2o") }
        val s = buildSpec()
        val e = assertThrows(InputError::class.java) { s.compute(s.defaults() + ("g" to "-5")) }
        assertTrue(e.message!!.contains("greater than 0"))
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("mol" to "lots")) }
    }
}
