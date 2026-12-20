package com.smallapps.networthtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Assets 350,000 + 40,000 + 1,250,000 + 1,800,000 + 120,000 = 3,560,000; liabilities 795,000; change 265,000 / 2,500,000 = 10.6%.
        val o = spec.compute(spec.defaults())
        assertEquals("2,765,000", o.items[0].second); assertEquals("3,560,000", o.items[1].second); assertEquals("795,000", o.items[2].second)
        assertEquals("22.3%", o.items[3].second); assertEquals("+265,000 (10.6%)", o.items[4].second)
        assertEquals(listOf("Car", "Asset", "1,800,000", "51%"), o.rows[0]); assertEquals("Gold (5 tola)", o.rows[1][0])
    }
    @Test fun commaInName() { assertEquals("Plot, phase 2" to 5.0, items("Plot, phase 2, 5", "Asset")[0]) }
    @Test fun negativeNet() {
        val o = spec.compute(mapOf("assets" to "Cash, 100", "debts" to "Loan, 300", "previous" to "-100"))
        assertEquals("-200", o.items[0].second); assertEquals("−100 (100.0%)", o.items[4].second); assertEquals(4, spec.compute(spec.defaults() + ("previous" to "")).items.size)
    }
    @Test fun thousandsInValues() {
        assertEquals(listOf("Car" to 1800000.0, "Gold" to 125000.0), items("Car, 1,800,000\nGold, 1,25,000", "Asset"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { items("Bank 5000", "Asset") }
        assertThrows(InputError::class.java) { items("Bank, -5", "Asset") }
        assertThrows(InputError::class.java) { spec.compute(mapOf("assets" to "", "debts" to "", "previous" to "")) }
    }
}
