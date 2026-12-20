package com.smallapps.creditcardduetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    @Test fun summary() {
        // Used 45,000 + 62,000 = 107,000 of 300,000 = 35.7%; Mastercard minimum 5% of 62,000 = 3,100; available 155,000 + 38,000.
        val o = run(); assertEquals("107,000 of 300,000", o.items[0].second); assertEquals("36%", o.items[1].second)
        assertEquals("Visa gold, Monday, 28 December 2026", o.items[2].second); assertEquals("2027-01-05", o.rows[1][1]); assertEquals("3,100", o.rows[1][5])
        assertEquals("193,000", o.items[4].second); assertEquals("5,350", o.items[5].second); assertTrue(o.note.startsWith("Mastercard above 30%"))
    }
    @Test fun shortMonth() { assertEquals("2027-02-28", nextDue(31, LocalDate.parse("2027-02-10")).toString()); assertEquals("2026-12-16", nextDue(16, LocalDate.parse("2026-12-16")).toString()) }
    @Test fun customMinimum() { assertEquals("1,000", run(mapOf("cards" to "Card, 50000, 10000, 1, 10")).rows[0][5]) }
    @Test fun zeroBalanceIsNotNextDue() {
        // UBL is due today (16th). Without it, Visa is due first (20 Dec) but owes nothing, so the next payment is the Mastercard on 5 Jan.
        val o = run(mapOf("cards" to "Visa, 100000, 0, 20\nMastercard, 50000, 12000, 5\nUBL, 80000, 4000, 16"))
        assertEquals("UBL, Wednesday, 16 December 2026", o.items[2].second); assertEquals("Today", o.rows[0][2])
        val o2 = run(mapOf("cards" to "Visa, 100000, 0, 20\nMastercard, 50000, 12000, 5"))
        assertEquals("Mastercard, Tuesday, 5 January 2027", o2.items[2].second)
        assertEquals("Nothing to pay", run(mapOf("cards" to "Visa, 100000, 0, 20")).items[2].second)
    }

    @Test fun warningLevel() {
        // Visa 45,000 / 200,000 = 22.5%, Mastercard 62%: at 20% both are flagged, at 70% neither.
        assertTrue(run(mapOf("alert" to "20")).note.startsWith("Visa gold, Mastercard above 20%"))
        assertTrue(run(mapOf("alert" to "70")).note.startsWith("Paying only the minimum"))
        assertThrows(InputError::class.java) { run(mapOf("alert" to "0")) }
    }

    @Test fun overLimit() {
        // 110,000 used on a 100,000 limit: 110% used, nothing available, minimum 5% = 5,500.
        val o = run(mapOf("cards" to "Visa, 100000, 110000, 28"))
        assertEquals("110%", o.items[1].second); assertEquals("0", o.items[4].second); assertEquals("5,500", o.items[5].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseCards("Visa, 100, 10, 32") }
        assertThrows(InputError::class.java) { parseCards("Visa, 0, 10, 5") }
        assertThrows(InputError::class.java) { parseCards("") }
    }

    @Test fun groupedAmountsAreRead() {
        val c = parseCards("Visa, 1,50,000, 42,500, 20")[0]
        assertEquals(150000.0, c.limit, 0.0); assertEquals(42500.0, c.used, 0.0); assertEquals(20, c.dueDay)
    }
}
