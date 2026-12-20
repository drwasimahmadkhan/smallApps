package com.smallapps.udhaarcreditbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val d = spec.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Aslam +5,000 - 2,000 = owes 3,000; Sana -15,000 + 5,000 = you owe 10,000; Bilal settled.
        val o = spec.compute(d)
        assertEquals("3,000", o.items[0].second); assertEquals("10,000", o.items[1].second); assertEquals("7,000 you owe", o.items[2].second)
        assertEquals(listOf("Sana", "You owe 10,000", "2026-11-01", "45"), o.rows[0]); assertEquals("Settled", o.rows[2][1])
    }
    @Test fun oldBalances() {
        // On 16 Dec: Aslam last 10 Nov = 36 days, Sana last 1 Nov = 45 days, Bilal settled (8 Dec, 8 days).
        assertEquals("Aslam, Sana", spec.compute(d).items[3].second)
        assertEquals("Sana", spec.compute(d + ("remind" to "40")).items[3].second)
        assertEquals("Nobody", spec.compute(d + ("remind" to "60")).items[3].second)
        assertEquals("8", spec.compute(d).rows[2][3])
    }
    @Test fun history() {
        val o = spec.compute(d + ("who" to "sana"))
        assertEquals("You owe 10,000", o.items[0].second); assertEquals("5,000", o.items[2].second); assertEquals("15,000", o.items[3].second)
        assertEquals(listOf("2026-09-20", "Took/got back 15,000", "You owe 15,000"), o.rows[0])
    }
    @Test fun historyInDateOrder() {
        // Typed out of order: the running balance follows the dates (+1,000 on 1 Dec, then -400 on 5 Dec).
        val o = spec.compute(d + mapOf("list" to "Ali, -400, 2026-12-05\nAli, +1,000, 2026-12-01", "who" to "ali"))
        assertEquals(listOf("2026-12-01", "Gave 1,000", "Owes you 1,000"), o.rows[0]); assertEquals("Owes you 600", o.rows[1][2])
        assertEquals("2 (in date order)", o.items[1].second)
    }
    @Test fun inFavour() {
        assertEquals("700 in your favour", spec.compute(d + mapOf("list" to "Ali, +1000\nAli, -300", "who" to "")).items[2].second)
        assertEquals("Even", spec.compute(d + mapOf("list" to "Ali, +1000\nBabar, -1000", "who" to "")).items[2].second)
    }
    @Test fun needsSign() {
        assertThrows(InputError::class.java) { parseEntries("Aslam, 500") }
        assertThrows(InputError::class.java) { parseEntries("Aslam, +0") }
        assertThrows(InputError::class.java) { spec.compute(d + ("who" to "Nobody")) }
        assertThrows(InputError::class.java) { spec.compute(d + mapOf("list" to "", "who" to "")) }
        val e = assertThrows(InputError::class.java) { spec.compute(d + ("today" to "2026-10-01")) }
        assertTrue(e.message!!.contains("after today"))
        assertThrows(InputError::class.java) { spec.compute(d + ("remind" to "0")) }
    }

    @Test fun groupedAmountsAreRead() {
        val e = parseEntries("Aslam, +5,000, 2026-12-01\nAslam, -1,25,000")
        assertEquals(5000.0, e[0].amount, 0.0); assertEquals(-125000.0, e[1].amount, 0.0)
    }
}
