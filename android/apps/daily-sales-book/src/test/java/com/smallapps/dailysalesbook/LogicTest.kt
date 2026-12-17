package com.smallapps.dailysalesbook

import com.smallapps.common.InputError
import com.smallapps.common.Rows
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
        assertEquals("9.4%", o.items[2].second); assertEquals("Profit after expenses (costed items only)" to "130", o.items[3]); assertEquals("Eggs (dozen)", o.items[4].second)
        assertEquals("21,640", o.items[5].second); assertEquals(listOf("Soap", "8", "880", "—"), o.rows[5])
    }
    @Test fun drawer() {
        // Expected 5,000 + 18,140 - 1,500 = 21,640.
        assertEquals("Matches", spec.compute(spec.defaults() + ("closing" to "21640")).items[6].second)
        assertEquals("140 short", spec.compute(spec.defaults() + ("closing" to "21500")).items[6].second)
    }
    @Test fun allCosted() { val o = spec.compute(mapOf("sales" to "Milk, 10, 200, 180", "expenses" to "", "opening" to "", "closing" to "")); assertEquals("200", o.items[1].second); assertEquals("10.0%", o.items[2].second) }
    @Test fun groupedPrices() {
        // 2 x 2,850 = 5,700 sales; cost 2 x 2,700 = 5,400 -> 300 profit = 5.3% (300 / 5,700 = 5.26%).
        assertEquals(listOf("Oil 5L", "2", "2,850", "2,700"), Rows.fields("Oil 5L, 2, 2,850, 2,700"))
        val o = spec.compute(mapOf("sales" to "Oil 5L, 2, 2,850, 2,700", "expenses" to "", "opening" to "1,500", "closing" to "7,200"))
        assertEquals("5,700", o.items[0].second); assertEquals("300", o.items[1].second); assertEquals("5.3%", o.items[2].second)
        assertEquals("Profit after expenses" to "300", o.items[3]); assertEquals("Matches", o.items[6].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSales("Sugar, 0, 10") }
        assertThrows(InputError::class.java) { parseSales("") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("closing" to "lots")) }
        // Written without spaces, 12,160,145 could be one number; only reading each comma as a separator
        // gives the 3 or 4 fields a sale has, so the line is read as 12 at 160, cost 145.
        val t = parseSales("Sugar,12,160,145")[0]
        assertEquals(12.0, t.qty, 0.0); assertEquals(160.0, t.price, 0.0); assertEquals(145.0, t.cost!!, 0.0)
        val e = assertThrows(InputError::class.java) { parseSales("Sugar") }
        assertTrue(e.message!!.contains("Line 1"))
        assertThrows(InputError::class.java) { parseSales("Oil, 2, 28,50") }
    }
}
