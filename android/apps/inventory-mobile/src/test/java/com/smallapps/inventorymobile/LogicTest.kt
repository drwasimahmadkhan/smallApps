package com.smallapps.inventorymobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")

    @Test fun defaults() {
        // Window = 3 Dec to 16 Dec (14 days). Sugar 40-10-12+20-25 = 13, sold 12+25 = 37 in window, 37/14 = 2.64/day,
        // 13/2.64 = 4.9 -> 4 days, order 37 + 15 - 13 = 39. Oil 24-6-9 = 9, sold 15, 8.4 -> 8 days, order 15 + 10 - 9 = 16.
        // Rice 8-8 = 0, sold 8, order 8 + 5 = 13. Tea 20 left (OK, 28 days). Soap 45 left, its sale on 2 Dec is outside the window.
        // Value 13x150 + 9x560 + 20x380 + 0 + 45x95 = 1,950 + 5,040 + 7,600 + 4,275 = 18,865.
        // Order cost 39x150 + 16x560 + 13x1,600 = 5,850 + 8,960 + 20,800 = 35,610. Used at cost 37x150 + 15x560 + 10x380 + 8x1,600 = 30,550.
        val o = s.compute(d)
        assertEquals("3 of 5: Rice 5 kg, Sugar 1 kg, Cooking oil 1 L", o.items[0].second)
        assertEquals("Rice 5 kg", o.items[1].second)
        assertEquals("18,865", o.items[2].second); assertEquals("35,610", o.items[3].second); assertEquals("30,550", o.items[4].second)
        assertEquals(listOf("Rice 5 kg", "0", "5", "0.57", "0", "13", "Out of stock"), o.rows[0])
        assertEquals(listOf("Sugar 1 kg", "13", "15", "2.64", "4", "39", "Low, reorder"), o.rows[1])
        assertEquals(listOf("Cooking oil 1 L", "9", "10", "1.07", "8", "16", "Low, reorder"), o.rows[2])
        assertEquals(listOf("Tea 190 g", "20", "12", "0.71", "28", "—", "OK"), o.rows[3])
        assertEquals(listOf("Soap", "45", "20", "0", "No recent sales", "—", "OK"), o.rows[4])
    }

    @Test fun allStocked() {
        // 10 sold in 7 days (10/7 = 1.43/day) from 50: 40 left, 40/(10/7) = 28 days.
        val o = s.compute(d + mapOf("items" to "Flour 10 kg, 50, 10, 1200", "moves" to "2026-12-15, flour 10 KG, -10", "window" to "7"))
        assertEquals("None, all items above their reorder level", o.items[0].second); assertEquals("None", o.items[1].second)
        assertEquals("48,000", o.items[2].second); assertEquals("0", o.items[3].second)
        assertEquals(listOf("Flour 10 kg", "40", "10", "1.43", "28", "—", "OK"), o.rows[0])
    }

    @Test fun lowWithoutSales() {
        // No sales: order just tops up to the reorder level (10 - 4 = 6).
        val o = s.compute(d + mapOf("items" to "Ghee 1 kg, 4, 10, 700", "moves" to ""))
        assertEquals(listOf("Ghee 1 kg", "4", "10", "0", "No recent sales", "6", "Low, reorder"), o.rows[0]); assertEquals("4,200", o.items[3].second)
    }

    @Test fun sameDayReceiptFirst() {
        // Rice: 8 at start, sold 10 and received 5 on the same day (sale typed first): 8 + 5 - 10 = 3, not an error.
        val o = s.compute(d + ("moves" to "2026-12-15, Rice 5 kg, -10\n2026-12-15, Rice 5 kg, +5"))
        assertEquals(listOf("Rice 5 kg", "3"), o.rows[0].subList(0, 2))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseItems("Sugar, 40, 15") }
        assertThrows(InputError::class.java) { parseItems("Sugar, forty, 15, 150") }
        assertThrows(InputError::class.java) { parseItems("Sugar, 40, 15, 150\nsugar, 10, 5, 150") }
        assertThrows(InputError::class.java) { s.compute(d + ("moves" to "2026-12-05, Salt, -2")) }
        assertThrows(InputError::class.java) { s.compute(d + ("moves" to "2026-12-20, Soap, -2")) }
        assertThrows(InputError::class.java) { s.compute(d + ("moves" to "2026-12-05, Soap, 2")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("moves" to "2026-12-05, Rice 5 kg, -9")) }
        assertEquals("Stock line 1: that takes Rice 5 kg below zero. Check the start stock or add the stock you received first.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("window" to "0")) }
        assertThrows(InputError::class.java) { s.compute(d + ("items" to "")) }
    }

    @Test fun groupedNumbersAreRead() {
        val items = parseItems("Sugar 50 kg, 1,200, 300, 7,250")
        assertEquals(1200.0, items[0].start, 0.0); assertEquals(300.0, items[0].reorderAt, 0.0); assertEquals(7250.0, items[0].cost, 0.0)
        val m = parseMoves("2026-12-05, Sugar 50 kg, -1,050\n2026-12-06, Sugar 50 kg, +2,000", items, LocalDate.of(2026, 12, 16))
        assertEquals(-1050.0, m[0].qty, 0.0); assertEquals(2000.0, m[1].qty, 0.0)
    }
}
