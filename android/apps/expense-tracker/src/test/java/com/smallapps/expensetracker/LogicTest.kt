package com.smallapps.expensetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // 850 + 300 + 1,200 + 4,500 + 600 + 2,500 = 9,950 over 1-5 Dec = 5 days, 1,990 a day; bills 4,500 / 9,950 = 45%.
        val o = spec.compute(spec.defaults())
        assertEquals("9,950", o.items[0].second); assertEquals("5", o.items[1].second); assertEquals("1,990", o.items[2].second); assertEquals("59,700", o.items[3].second)
        assertEquals("Bills (45%)", o.items[4].second); assertEquals(listOf("Food", "2,650", "27%", "3"), o.rows[2]); assertEquals("4,500 on Bills", o.items[5].second)
    }
    @Test fun caseMerges() { assertEquals(1, spec.compute(mapOf("list" to "2026-01-01, food, 5\n2026-01-01, Food, 5")).rows.size) }
    @Test fun dateFilter() {
        val o = spec.compute(spec.defaults() + mapOf("from" to "2026-12-02", "to" to "2026-12-03"))
        assertEquals("5,700", o.items[0].second); assertEquals("2", o.items[1].second); assertEquals("2,850", o.items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSpends("2026-13-01, Food, 5") }
        assertThrows(InputError::class.java) { parseSpends("2026-12-01, Food, -5") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("from" to "2026-12-05", "to" to "2026-12-01")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("from" to "2027-01-01")) }
        assertThrows(InputError::class.java) { parseSpends("2026-12-01, Food, 1,5") }
        assertThrows(InputError::class.java) { parseSpends("2026-12-01, Food") }
        val e = assertThrows(InputError::class.java) { spec.compute(mapOf("list" to "")) }
        assertEquals("Add at least one expense.", e.message)
    }

    @Test fun openEndedRange() {
        // From 3 Dec with no end: 4,500 + 600 + 2,500 = 7,600 over 3 to 5 Dec = 3 days, 2,533 a day; transport 2,500 / 7,600 = 33%.
        val o = spec.compute(spec.defaults() + ("from" to "2026-12-03"))
        assertEquals("7,600", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("2,533", o.items[2].second)
        assertEquals(listOf("Transport", "2,500", "33%", "1"), o.rows[1])
    }

    @Test fun groupedAmountsAreRead() {
        val s = parseSpends("2026-12-01, Rent, 45,000, December, paid late")[0]
        assertEquals(45000.0, s.amount, 0.0); assertEquals("December, paid late", s.note)
        // Lakh grouping, and no spaces after the commas.
        assertEquals(125000.0, parseSpends("2026-12-01,Fees,1,25,000")[0].amount, 0.0)
    }
}
