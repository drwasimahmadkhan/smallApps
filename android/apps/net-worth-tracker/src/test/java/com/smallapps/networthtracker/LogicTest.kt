package com.smallapps.networthtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + ("today" to "2026-12-01") + m)
    @Test fun defaults() {
        // Assets 350,000 + 40,000 + 1,250,000 + 1,800,000 + 120,000 = 3,560,000; liabilities 795,000; net 2,765,000; debt 795/3,560 = 22.3%.
        // Since 30 June (2,500,000): +265,000 = 10.6%. Since 1 January (2,300,000): +465,000 over 11 whole months = 42,272.7 a month.
        val o = run(emptyMap())
        assertEquals("2,765,000", o.items[0].second); assertEquals("3,560,000", o.items[1].second); assertEquals("795,000", o.items[2].second)
        assertEquals("22.3%", o.items[3].second); assertEquals("Change since 2026-06-30" to "+265,000 (10.6%)", o.items[4])
        assertEquals("Average change per month (over 11 months)" to "+42,273", o.items[5])
        assertEquals(listOf("Car", "Asset", "1,800,000", "51%"), o.rows[0]); assertEquals("Gold (5 tola)", o.rows[1][0])
        assertTrue(o.text!!.endsWith("2026-12-01   2,765,000   (today)"))
    }
    @Test fun groupedValuesAndCommaNames() {
        // A value written with grouping commas must not be cut at its last comma (it once read "Gold, 1,250" = 0).
        assertEquals("Gold" to 1250000.0, items("Gold, 1,250,000", "Asset")[0])
        assertEquals("Plot, phase 2" to 5.0, items("Plot, phase 2, 5", "Asset")[0])
        assertEquals("Car" to 1800000.0, items("Car,18,00,000", "Asset")[0])
    }
    @Test fun negativeNet() {
        val o = spec.compute(mapOf("assets" to "Cash, 100", "debts" to "Loan, 300", "history" to "2026-11-20, -100", "today" to "2026-12-01"))
        assertEquals("-200", o.items[0].second); assertEquals("−100 (100.0%)", o.items[4].second)
        // Under one whole month of history: no monthly average line.
        assertEquals(5, o.items.size)
        val none = run(mapOf("history" to "")); assertEquals(4, none.items.size); assertNull(none.text)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { items("Bank 5000", "Asset") }
        assertThrows(InputError::class.java) { items("Bank, -5", "Asset") }
        assertTrue(assertThrows(InputError::class.java) { items("Bank, 12,5", "Asset") }.message!!.contains("Commas"))
        assertThrows(InputError::class.java) { spec.compute(mapOf("assets" to "", "debts" to "", "history" to "", "today" to "2026-12-01")) }
        assertThrows(InputError::class.java) { run(mapOf("history" to "2027-01-01, 5")) }
        assertThrows(InputError::class.java) { run(mapOf("history" to "2026-05-01, 5\n2026-05-01, 6")) }
        assertThrows(InputError::class.java) { run(mapOf("history" to "last year, 5")) }
    }
}
