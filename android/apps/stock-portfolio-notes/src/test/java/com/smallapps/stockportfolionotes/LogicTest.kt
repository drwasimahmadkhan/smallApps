package com.smallapps.stockportfolionotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // OGDC: 100 @ 120 + 50 = 12,050; 200 @ 150 + 100 = 30,100; 300 shares cost 42,150, avg 140.50.
        // Sell 100 @ 200 - 80 = 19,920 received; cost out 14,050; realised +5,870; left 200 @ 140.50 = 28,100.
        // Value 200 x 215.30 = 43,060, gain 14,960 (53.2%).
        // HBL: 500 @ 100 = 50,000, +50 bonus = 550 shares, avg 90.91; value 550 x 110 = 60,500, gain 10,500 (21.0%). Dividend 2,000.
        // LUCK: 10 @ 800 then sold @ 750: realised -500.
        // Invested 78,100; value 103,560; unrealised 25,460 = 32.60%; realised 5,370; total 25,460 + 5,370 + 2,000 = 32,830.
        val o = run()
        assertEquals("Rs 78,100.00", o.items[0].second)
        assertEquals("Rs 103,560.00", o.items[1].second)
        assertEquals("+Rs 25,460.00 (32.60%)", o.items[2].second)
        assertEquals("+Rs 5,370.00", o.items[3].second)
        assertEquals("Rs 2,000.00", o.items[4].second)
        assertEquals("+Rs 32,830.00", o.items[5].second)
        assertEquals("HBL, 58.4% of value", o.items[6].second)
        assertEquals(listOf("HBL", "550", "90.91", "50,000.00", "110.00", "60,500.00", "+Rs 10,500.00 (21.0%)"), o.rows[0])
        assertEquals(listOf("OGDC", "200", "140.50", "28,100.00", "215.30", "43,060.00", "+Rs 14,960.00 (53.2%)"), o.rows[1])
        assertEquals(listOf("LUCK", "0", "—", "—", "—", "Sold out", "Realised -Rs 500.00"), o.rows[2])
    }

    @Test fun averageAfterSaleAndFilter() {
        val h = holdings(parseTrades("2026-01-01 buy 1,000 ABC @ 10\n2026-01-02 buy 1000 ABC @ 20\n2026-01-03 sell 500 ABC @ 30"))
        // 2,000 shares cost 30,000 (avg 15); sell 500: received 15,000, cost out 7,500, profit 7,500; 1,500 left at 15.
        assertEquals(1500.0, h.getValue("ABC").shares, 1e-9); assertEquals(15.0, h.getValue("ABC").avg, 1e-9); assertEquals(7500.0, h.getValue("ABC").realized, 1e-9)
        val o = run(mapOf("search" to "og", "showSold" to "false"))
        assertEquals(1, o.rows.size); assertEquals("Rs 28,100.00", o.items[0].second)
        // Out of date order: the sale is dated after the buy, so it still works.
        assertEquals(0.0, holdings(parseTrades("2026-02-01 sell 5 X @ 10\n2026-01-01 buy 5 X @ 8")).getValue("X").shares, 1e-9)
    }

    @Test fun missingPrice() {
        val o = run(mapOf("prices" to "OGDC 215.30"))
        assertEquals("Rs 43,060.00 (no price for HBL)", o.items[1].second)
        assertEquals("+Rs 14,960.00 (53.24%)", o.items[2].second)
        assertEquals("Add prices to see it", run(mapOf("prices" to "")).items[1].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTrades("") }
        assertThrows(InputError::class.java) { parseTrades("2026-01-10 buy 100 OGDC 120") }
        assertThrows(InputError::class.java) { parseTrades("2026-01-10 buy 100 OGDC @ 120,50") }
        assertThrows(InputError::class.java) { parseTrades("2026-01-10 buy -5 OGDC @ 120") }
        assertThrows(InputError::class.java) { parseTrades("2026-02-30 buy 5 OGDC @ 120") }
        assertThrows(InputError::class.java) { holdings(parseTrades("2026-01-10 buy 5 OGDC @ 120\n2026-01-11 sell 6 OGDC @ 120")) }
        assertThrows(InputError::class.java) { run(mapOf("prices" to "PSO 300")) }
        assertThrows(InputError::class.java) { holdings(parseTrades("2026-01-10 dividend PSO 500\n2026-02-10 buy 5 PSO @ 300")) }
        assertThrows(InputError::class.java) { holdings(parseTrades("2026-01-10 bonus 5 PSO")) }
        assertThrows(InputError::class.java) { run(mapOf("prices" to "OGDC abc")) }
        assertThrows(InputError::class.java) { run(mapOf("search" to "ZZZ")) }
        val e = assertThrows(InputError::class.java) { parseTrades("2026-01-10 buy 100 OGDC @ 1,20") }
        assertEquals("Price on line 1: \"1,20\" is not a number. Use a dot for decimals, like 120.50.", e.message)
    }
}
