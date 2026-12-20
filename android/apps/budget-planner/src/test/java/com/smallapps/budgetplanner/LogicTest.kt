package com.smallapps.budgetplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val d = spec.defaults() + ("today" to "2026-12-16")

    @Test fun defaults() {
        // Limits 40,000 + 25,000 + 12,000 + 10,000 + 15,000 + 8,000 = 110,000.
        // Spent 40,000 + 22,500 + 13,200 + 6,000 + 2,500 = 84,200 = 76.5% of plan; 25,800 left.
        // 16 December: 31 - 16 + 1 = 16 days left, 25,800 / 16 = 1,612.5 -> 1,613 a day.
        val o = spec.compute(d)
        assertEquals("110,000", o.items[0].second); assertEquals("84,200 (77% of plan)", o.items[1].second)
        assertEquals("Left in budget" to "25,800", o.items[2]); assertEquals("Unplanned income" to "10,000", o.items[3])
        assertEquals("Can spend a day (16 days left, today included)" to "1,613", o.items[4]); assertEquals("Bills", o.items[5].second)
        assertEquals(listOf("Food", "25,000", "22,500", "2,500", "90%"), o.rows[1])
        assertEquals(listOf("Bills", "12,000", "13,200", "Over 1,200", "110%"), o.rows[2])
        assertEquals("15,000", o.rows[4][3])
    }

    @Test fun groupedAmountsAndLeapMonth() {
        // "1,25,000" is lakh grouping for 125,000; 29 Feb 2028 minus day 20 plus today = 10 days, 100,000 left / 10 = 10,000.
        val o = spec.compute(d + mapOf("limits" to "Rent, 1,25,000", "spent" to "Rent, 25,000", "today" to "2028-02-20"))
        assertEquals("125,000", o.items[0].second); assertEquals("100,000", o.items[2].second)
        assertEquals("Can spend a day (10 days left, today included)" to "10,000", o.items[4])
    }

    @Test fun noLimitAndOverspent() {
        assertEquals("Bills, Gifts", spec.compute(d + ("spent" to "Bills, 13000\nGifts, 10")).items[5].second)
        assertEquals("No limit", spec.compute(d + ("spent" to "Gifts, 10")).rows.last()[4])
        // Spending 120,000 against a 110,000 plan: over by 10,000 and nothing left to spend a day.
        val o = spec.compute(d + ("spent" to "Rent, 120000"))
        assertEquals("Over budget by" to "10,000", o.items[2]); assertEquals("0", o.items[4].second)
    }

    @Test fun overIncome() {
        val o = spec.compute(d + ("income" to "100000")); assertEquals("Plan is above income by" to "10,000", o.items[3])
        assertEquals("None", spec.compute(d + ("spent" to "")).items[5].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(d + ("today" to "2026-12-32")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("limits" to "")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("limits" to "Rent, 0")) }
        val e = assertThrows(InputError::class.java) { spec.compute(d + ("spent" to "Food 500")) }
        assertTrue(e.message!!.contains("category, amount"))
        val c = assertThrows(InputError::class.java) { spec.compute(d + ("spent" to "Food, 1,5")) }
        assertTrue(c.message!!.contains("Commas"))
        assertThrows(InputError::class.java) { spec.compute(d + ("income" to "lots")) }
    }
}
