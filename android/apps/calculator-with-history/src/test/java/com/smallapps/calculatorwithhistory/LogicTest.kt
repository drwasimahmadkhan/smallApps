package com.smallapps.calculatorwithhistory

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    private fun calc(s: String, ans: Double? = null, mem: Double = 0.0) = Calc(s, ans, mem).run()

    @Test fun defaults() {
        // 1,250 + 340 = 1,590; x 3 = 4,770; - 500 = 4,270. 12,500 / 4 = 3,125; + 17% = 3,125 + 531.25 = 3,656.25.
        // 45 x 120 = 5,400; - 10% = 4,860. M x 3 = 280 x 3 = 840. GT = 4,270 + 3,656.25 + 4,860 + 840 = 13,626.25.
        val o = run()
        assertEquals("840", o.items[0].second)
        assertEquals("13,626.25", o.items[1].second)
        assertEquals("4, in 8 lines", o.items[2].second)
        assertEquals("5,400", o.items[3].second)
        assertEquals(listOf("2", "4,270", "3,656.25", "4,860"), listOf(o.rows[1][0], o.rows[2][2], o.rows[4][2], o.rows[6][2]))
        assertEquals(listOf("5", "+ 17%", "3,656.25", "with sales tax"), o.rows[4])
        assertTrue(o.text!!.startsWith("1250 + 340 = 1,590   (groceries)\n× 3 = 4,770\n"))
    }

    @Test fun arithmetic() {
        assertEquals(14.0, calc("2 + 3 × 4"), 0.0)
        assertEquals(20.0, calc("(2 + 3) × 4"), 0.0)
        assertEquals(-4.0, calc("-2^2"), 0.0)
        assertEquals(512.0, calc("2^3^2"), 0.0)
        assertEquals(0.5, calc("2^-1"), 0.0)
        assertEquals(12.0, calc("√144"), 0.0); assertEquals(5.0, calc("sqrt(9) + 2"), 0.0)
        assertEquals(2200.0, calc("2000 + 10%"), 1e-9); assertEquals(1710.0, calc("2000 - 10% - 5%"), 1e-9)
        assertEquals(300.0, calc("2000 × 15%"), 1e-9); assertEquals(0.5, calc("50%"), 0.0)
        assertEquals(125000.0, calc("1,25,000"), 0.0); assertEquals(7.5, calc("15 ÷ 2"), 0.0); assertEquals(30.0, calc("ans x 3", ans = 10.0), 0.0)
        assertEquals(0.3, calc("0.1 + 0.2"), 1e-12)
    }

    @Test fun displayOptions() {
        val o = run(mapOf("tape" to "10 / 3\n= \n× 1000000", "decimals" to "4", "commas" to "false"))
        assertEquals("3333333.3333", o.items[0].second)
        assertEquals("1, in 2 lines", o.items[2].second)
        assertEquals("3.3333", o.rows[0][2])
        assertEquals("-0.5", run(mapOf("tape" to "1 - 1.5")).items[0].second)
        // Whole answers at the limit keep all their zeros with 0 decimals: 999,999,999,999,999.6 rounds to 1,000,000,000,000,000.
        assertEquals("1,000,000,000,000,000", run(mapOf("tape" to "1,000,000,000,000,000", "decimals" to "0")).items[0].second)
        assertEquals("1000000000000000", run(mapOf("tape" to "999999999999999.6", "decimals" to "0", "commas" to "false")).items[0].second)
        assertEquals("3", run(mapOf("tape" to "10 / 4", "decimals" to "0")).items[0].second) // 2.5 rounds half up to 3
        // Lakh grouping in a tape line: 1,25,000 - 8,400 = 1,16,600 (shown with thousands commas).
        assertEquals("116,600", run(mapOf("tape" to "1,25,000 - 8,400")).items[0].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { runTape("", 0.0) }
        assertThrows(InputError::class.java) { runTape("× 3", 0.0) }
        assertThrows(InputError::class.java) { runTape("5 / 0", 0.0) }
        assertThrows(InputError::class.java) { runTape("5 / (2 - 2)", 0.0) }
        assertThrows(InputError::class.java) { runTape("2 + apple", 0.0) }
        assertThrows(InputError::class.java) { runTape("(2 + 3", 0.0) }
        assertThrows(InputError::class.java) { runTape("√(0 - 4)", 0.0) }
        assertThrows(InputError::class.java) { runTape("10^20", 0.0) }
        assertThrows(InputError::class.java) { runTape("# only a note", 0.0) }
        val e = assertThrows(InputError::class.java) { runTape("2 +", 0.0) }
        assertTrue(e.message!!.contains("ends too soon"))
        assertThrows(InputError::class.java) { run(mapOf("decimals" to "11")) }
    }
}
