package com.smallapps.budgetplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    val d = spec.defaults() + mapOf("day" to "16", "days" to "31")
    @Test fun defaults() {
        // Limits sum to 110,000; spent 84,200 = 76.5%; 25,800 left over 16 days = 1,612.5 a day.
        val o = spec.compute(d)
        assertEquals("110,000", o.items[0].second); assertEquals("84,200 (77%)", o.items[1].second); assertEquals("25,800", o.items[2].second)
        assertEquals("Unplanned income" to "10,000", o.items[3]); assertEquals("1,613", o.items[4].second); assertEquals("Bills", o.items[5].second)
        assertEquals(listOf("Food", "25,000", "22,500", "2,500"), o.rows[1]); assertEquals("Over 1,200", o.rows[2][3]); assertEquals("15,000", o.rows[4][3])
    }
    @Test fun noLimit() { assertEquals("Bills, Gifts", spec.compute(d + ("spent" to "Bills, 13000\nGifts, 10")).items[5].second) }
    @Test fun overIncome() {
        val o = spec.compute(d + ("income" to "100000")); assertEquals("Plan is above income by" to "10,000", o.items[3])
        assertEquals("None", spec.compute(d + ("spent" to "")).items[5].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(d + ("day" to "32")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("limits" to "")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("spent" to "Food 500")) }
    }
}
