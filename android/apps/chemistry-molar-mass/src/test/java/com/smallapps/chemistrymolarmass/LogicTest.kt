package com.smallapps.chemistrymolarmass

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun water() = assertEquals(18.015, molarMass(parseFormula("H2O")), 1e-3)
    @Test fun brackets() { assertEquals(mapOf("Ca" to 1, "O" to 2, "H" to 2), parseFormula("Ca(OH)2")); assertEquals(74.092, molarMass(parseFormula("Ca(OH)2")), 1e-3) }
    @Test fun hydrate() = assertEquals(249.68, molarMass(parseFormula("CuSO4·5H2O")), 0.01)
    @Test fun nested() = assertEquals(mapOf("Fe" to 7, "C" to 18, "N" to 18), parseFormula("Fe4[Fe(CN)6]3"))
    @Test fun errors() { assertThrows(InputError::class.java) { parseFormula("Xx2") }; assertThrows(InputError::class.java) { parseFormula("Ca(OH2") } }
}
