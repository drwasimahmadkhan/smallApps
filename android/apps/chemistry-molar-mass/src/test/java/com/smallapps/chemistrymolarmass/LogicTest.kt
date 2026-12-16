package com.smallapps.chemistrymolarmass

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun water() { assertEquals(18.015, molarMass(parseFormula("H2O")), 1e-3); assertEquals(58.44, molarMass(parseFormula("NaCl")), 1e-2) }
    @Test fun brackets() { assertEquals(mapOf("Ca" to 1, "O" to 2, "H" to 2), parseFormula("Ca(OH)2")); assertEquals(74.092, molarMass(parseFormula("Ca(OH)2")), 1e-3) }
    @Test fun hydrate() { assertEquals(249.68, molarMass(parseFormula("CuSO4·5H2O")), 0.01); assertEquals(249.68, molarMass(parseFormula("CuSO4.5H2O")), 0.01) }
    @Test fun nested() { assertEquals(mapOf("Fe" to 7, "C" to 18, "N" to 18), parseFormula("Fe4[Fe(CN)6]3")); assertEquals(106.42, molarMass(parseFormula("Pd")), 1e-9) }
    @Test fun screen() {
        // 9.008 g of water / 18.015 g/mol = 0.500 mol; H is 2 x 1.008 / 18.015 = 11.19%.
        val s = buildSpec(); val o = s.compute(mapOf("f" to "H2O", "g" to "9.0075"))
        assertEquals("18.015 g/mol", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("0.5", o.items[2].second); assertEquals(listOf("H", "2", "11.19%"), o.rows[0])
    }
    @Test fun errors() {
        assertThrows(InputError::class.java) { parseFormula("Xx2") }; assertThrows(InputError::class.java) { parseFormula("Ca(OH2") }
        assertThrows(InputError::class.java) { parseFormula("H99999999999") }; assertThrows(InputError::class.java) { parseFormula("((H1000)1000)1000") }; assertThrows(InputError::class.java) { parseFormula("") }
    }
}
