package com.smallapps.sadaqahtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("month" to "2026-12")
    @Test fun defaults() {
        // Target 5% of 120,000 = 6,000. December 3,000 + 1,500 = 4,500 -> 1,500 still to give, 4,500 / 120,000 = 3.75% -> 3.8%.
        // Oct 6,500 (met), Nov 3,000, Dec 4,500: year 14,000 over 3 months = 4,667 a month, 1 of 3 met.
        val o = s.compute(d)
        assertEquals("4,500", o.items[0].second); assertEquals("6,000", o.items[1].second); assertEquals("1,500", o.items[2].second)
        assertEquals("3.8%", o.items[3].second); assertEquals("2", o.items[4].second); assertEquals("14,000", o.items[5].second)
        assertEquals("4,667", o.items[6].second); assertEquals("1 of 3", o.items[7].second)
        assertEquals(listOf("2026-10", "6,500", "2", "Met"), o.rows[0]); assertEquals(listOf("2026-11", "3,000", "2", "3,000 short"), o.rows[1])
        assertEquals("2026-12-04  3,000  Ration for Bashir\n2026-12-11  1,500  Masjid box", o.text)
    }
    @Test fun fixedTarget() {
        val o = s.compute(d + mapOf("target" to "4,000", "income" to ""))
        assertEquals("Target met", o.items[2].second); assertEquals("—", o.items[3].second); assertEquals("2 of 3", o.items[7].second)
    }
    @Test fun emptyMonth() {
        val o = s.compute(d + ("month" to "2027-01"))
        assertEquals("0", o.items[0].second); assertEquals("6,000", o.items[2].second); assertEquals(1, o.rows.size); assertNull(o.text)
    }
    @Test fun targets() { assertEquals(3000.0, monthlyTarget("2.5%", 120000.0)!!, 1e-9); assertNull(monthlyTarget(" ", null)); assertNull(monthlyTarget("0", null)) }
    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { monthlyTarget("5%", null) }
        assertEquals("Enter your monthly income to use a percent target.", e.message)
        assertThrows(InputError::class.java) { parseGifts("2026-12-01") }
        assertThrows(InputError::class.java) { parseGifts("2026-12-01, -500, Edhi") }
        assertThrows(InputError::class.java) { s.compute(d + ("month" to "12-2026")) }
        assertThrows(InputError::class.java) { monthlyTarget("150%", 1000.0) }
    }

    @Test fun groupedAmountIsRead() {
        // With split(",", limit = 3) "3,000" became 3 and the note "000, Masjid box".
        val g = parseGifts("2026-12-04, 3,000, Masjid box, for Ali, Ahmed")[0]
        assertEquals(3000.0, g.amount, 0.0); assertEquals("Masjid box, for Ali, Ahmed", g.to)
        assertEquals(125000.0, parseGifts("2026-12-04, 1,25,000")[0].amount, 0.0)
    }
}
