package com.smallapps.udhaarcreditbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Aslam +5,000 - 2,000 = owes 3,000; Sana -15,000 + 5,000 = you owe 10,000; Bilal settled.
        val o = spec.compute(spec.defaults())
        assertEquals("3,000", o.items[0].second); assertEquals("10,000", o.items[1].second); assertEquals("7,000 you owe", o.items[2].second)
        assertEquals(listOf("Sana", "You owe 10,000", "2026-11-01"), o.rows[0]); assertEquals("Settled", o.rows[2][1])
    }
    @Test fun history() {
        val o = spec.compute(spec.defaults() + ("who" to "sana"))
        assertEquals("You owe 10,000", o.items[0].second); assertEquals("5,000", o.items[2].second); assertEquals("15,000", o.items[3].second)
        assertEquals(listOf("2026-09-20", "Took/got back 15,000", "You owe 15,000"), o.rows[0])
    }
    @Test fun inFavour() { assertEquals("700 in your favour", spec.compute(mapOf("list" to "Ali, +1000\nAli, -300", "who" to "")).items[2].second) }
    @Test fun needsSign() {
        assertThrows(InputError::class.java) { parseEntries("Aslam, 500") }
        assertThrows(InputError::class.java) { parseEntries("Aslam, +0") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("who" to "Nobody")) }
        assertThrows(InputError::class.java) { spec.compute(mapOf("list" to "", "who" to "")) }
    }

    @Test fun groupedAmountsAreRead() {
        val e = parseEntries("Aslam, +5,000, 2026-12-01\nAslam, -1,25,000")
        assertEquals(5000.0, e[0].amount, 0.0); assertEquals(-125000.0, e[1].amount, 0.0)
    }
}
