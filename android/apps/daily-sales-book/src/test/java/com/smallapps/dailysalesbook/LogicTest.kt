package com.smallapps.dailysalesbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Sales 1,920 + 3,360 + 3,780 + 5,400 + 2,800 + 880 = 18,140; profit 180 + 240 + 360 + 450 + 400 = 1,630 on 17,260 of costed sales = 9.4%.
        val o = spec.compute(spec.defaults())
        assertEquals("18,140", o.items[0].second); assertEquals("1,630 (without 1 item with no cost)", o.items[1].second)
        assertEquals("9.4%", o.items[2].second); assertEquals("130", o.items[3].second); assertEquals("Eggs (dozen)", o.items[4].second)
        assertEquals("21,640", o.items[5].second); assertEquals(listOf("Soap", "8", "880", "—"), o.rows[5])
    }
    @Test fun drawer() {
        // Expected 5,000 + 18,140 - 1,500 = 21,640.
        assertEquals("Matches", spec.compute(spec.defaults() + ("closing" to "21640")).items[6].second)
        assertEquals("140 short", spec.compute(spec.defaults() + ("closing" to "21500")).items[6].second)
    }
    @Test fun allCosted() { val o = spec.compute(mapOf("sales" to "Milk, 10, 200, 180", "expenses" to "", "opening" to "", "closing" to "")); assertEquals("200", o.items[1].second); assertEquals("10.0%", o.items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSales("Sugar, 0, 10") }
        assertThrows(InputError::class.java) { parseSales("") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("closing" to "lots")) }
    }
}
