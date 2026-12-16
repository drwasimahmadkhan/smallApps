package com.smallapps.expensetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("9,950", o.items[0].second); assertEquals("5", o.items[1].second); assertEquals("1,990", o.items[2].second)
        assertEquals("Bills (45%)", o.items[3].second); assertEquals(listOf("Food", "2,650", "27%", "3"), o.rows[2])
    }
    @Test fun caseMerges() = assertEquals(1, buildSpec().compute(mapOf("list" to "2026-01-01, food, 5\n2026-01-01, Food, 5")).rows.size)
    @Test fun bad() { assertThrows(InputError::class.java) { parseSpends("2026-13-01, Food, 5") } }
}
