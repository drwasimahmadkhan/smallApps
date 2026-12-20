package com.smallapps.periodictablemobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun iron() {
        val o = run()
        assertEquals("Iron (Fe)" to "Atomic number 26", o.items[0])
        assertEquals("55.845 u (g/mol)", o.items[1].second)
        assertEquals("Period 4, group 8, d-block", o.items[2].second)
        assertEquals("Transition metal", o.items[3].second)
        assertEquals("Solid", o.items[4].second)
        assertEquals("[Ar] 3d6 4s2", o.items[5].second)
        assertEquals("2, 8, 14, 2 (K, L, M, N)", o.items[6].second)
        assertEquals("26 each", o.items[7].second)
        assertEquals(listOf("Fe", "Ru", "Os", "Hs"), o.rows.map { it[1] })
        assertEquals("1s2 2s2 2p6 3s2 3p6 3d6 4s2", run(mapOf("full" to "true")).items[5].second)
    }

    @Test fun configurations() {
        // Textbook values, including the well-known exceptions (half-filled and filled d shells).
        assertEquals("1s2", shortConfig(2)); assertEquals("1s2 2s2 2p6 3s2 3p5", fullConfig(17)); assertEquals("[Ar] 4s1", shortConfig(19))
        assertEquals("[Ar] 3d5 4s1", shortConfig(24)); assertEquals("[Ar] 3d10 4s1", shortConfig(29)); assertEquals("[Kr] 4d10", shortConfig(46))
        assertEquals("[Xe] 4f7 5d1 6s2", shortConfig(64)); assertEquals("[Xe] 4f14 5d10 6s1", shortConfig(79)); assertEquals("[Rn] 5f3 6d1 7s2", shortConfig(92))
        assertEquals("[Rn] 5f14 7s2 7p1", shortConfig(103)); assertEquals("[Rn] 5f14 6d10 7s2 7p6", shortConfig(118))
        assertEquals(listOf(2, 8, 8, 2), shells(20)); assertEquals(listOf(2, 8, 18, 32, 32, 18, 8), shells(118))
        for (z in 1..118) assertEquals("electrons of $z", z, configuration(z).sumOf { it.second })
    }

    @Test fun tableFacts() {
        assertEquals(118, ELEMENTS.size); assertEquals(118, ELEMENTS.map { it.symbol }.toSet().size)
        assertEquals("Og", ELEMENTS[117].symbol); assertEquals("12.011", ELEMENTS[5].weight); assertEquals("Mercury", ELEMENTS[79].name)
        assertEquals(listOf(2, 8, 8, 18, 18, 32, 32), (1..7).map { p -> ELEMENTS.count { it.period == p } })
        assertEquals(listOf(7, 6, 7), listOf(1, 2, 18).map { g -> ELEMENTS.count { it.group == g } })
        assertNull(find("La").group); assertEquals(3, find("Sc").group); assertEquals(4, find("72").group); assertEquals(13, find("aluminum").group)
        val cl = run(mapOf("q" to "cl", "list" to "Same group"))
        assertEquals("Halogen", cl.items[3].second); assertEquals("Gas", cl.items[4].second); assertEquals("17 each, 7 valence electrons", cl.items[7].second)
        assertEquals(listOf("F", "Cl", "Br", "I", "At", "Ts"), cl.rows.map { it[1] })
        val nd = run(mapOf("q" to "neodymium"))
        assertEquals("Period 6, lanthanide series, f-block", nd.items[2].second); assertEquals(15, nd.rows.size)
        assertEquals("Liquid", run(mapOf("q" to "HG")).items[4].second)
        assertEquals("Sulfur", find("Sulphur").name); assertEquals("Magnesium", find("magne").name); assertEquals("Neon", find("ne").name)
        assertEquals("[267] (mass number of its longest-lived isotope)", run(mapOf("q" to "104")).items[1].second)
        assertEquals("Transition metal (predicted), radioactive", run(mapOf("q" to "Rf")).items[3].second)
        assertEquals(6, run(mapOf("q" to "argon", "list" to "Same category")).rows.size)
        assertEquals(2, run(mapOf("q" to "1", "list" to "Same period")).rows.size)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { find("") }
        assertThrows(InputError::class.java) { find("0") }
        assertThrows(InputError::class.java) { find("119") }
        assertThrows(InputError::class.java) { find("99999999999999") }
        assertThrows(InputError::class.java) { find("Kryptonite") }
        val e = assertThrows(InputError::class.java) { find("Ber") }
        assertEquals("\"Ber\" could be Beryllium, Berkelium. Type more letters.", e.message)
    }
}
