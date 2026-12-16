package com.smallapps.budgetplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + mapOf("day" to "16", "days" to "31")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("110,000", o.items[0].second); assertEquals("84,200 (77%)", o.items[1].second); assertEquals("25,800", o.items[2].second)
        assertEquals("Unplanned income" to "10,000", o.items[3]); assertEquals("1,613", o.items[4].second); assertEquals("Bills", o.items[5].second)
        assertEquals(listOf("Food", "25,000", "22,500", "2,500"), o.rows[1]); assertEquals("Over 1,200", o.rows[2][3]); assertEquals("15,000", o.rows[4][3])
    }
    @Test fun noLimit() = assertEquals("Bills, Gifts", buildSpec().compute(d + ("spent" to "Bills, 13000\nGifts, 10")).items[5].second)
    @Test fun badDay() { assertThrows(InputError::class.java) { buildSpec().compute(d + ("day" to "32")) } }
}
