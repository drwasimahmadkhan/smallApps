package com.smallapps.electricitybillcalculatorpk

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun stepSlabs() {
        // 12,700 - 12,450 = 250 units: 100 x 22.44 = 2,244 + 100 x 28.91 = 2,891 + 50 x 33.10 = 1,655 -> 6,790.
        // Duty 1.5% = 101.85, sales tax 18% of 6,790 = 1,222.20, TV fee 35: total 8,149.05; 8,149.05 / 250 = 32.60 a unit.
        val o = run()
        assertEquals("Rs 8,149", o.items[0].second); assertEquals("250", o.items[1].second)
        assertEquals("Rs 6,790.00", o.items[2].second); assertEquals("Rs 101.85", o.items[4].second); assertEquals("Rs 1,222.20", o.items[5].second)
        assertEquals("Rs 32.60", o.items[7].second)
        assertEquals("50 more units stay at Rs 33.1; units past 300 cost Rs 37.99", o.items[8].second)
        assertEquals(listOf("201 to 300", "33.1", "50", "1,655.00"), o.rows[2])
        assertEquals(3, o.rows.size)
    }

    @Test fun singleRateAndFpa() {
        // All 250 units at Rs 33.10 = 8,275; duty 124.125; tax 1,489.50; TV 35: 9,923.625 -> Rs 9,924.
        val s = run(mapOf("method" to SINGLE))
        assertEquals("Rs 9,924", s.items[0].second); assertEquals(listOf("201 to 300", "33.1", "250", "8,275.00"), s.rows[0])
        assertEquals("51 more units would put every unit at Rs 37.99", s.items[8].second)
        // FPA Rs 2.50 x 250 = 625; tax 18% of (6,790 + 625) = 1,334.70; total 6,790 + 625 + 101.85 + 1,334.70 + 35 = 8,886.55.
        val f = run(mapOf("fpa" to "2.5"))
        assertEquals("Rs 625.00", f.items[3].second); assertEquals("Rs 1,334.70", f.items[5].second); assertEquals("Rs 8,887", f.items[0].second)
    }

    @Test fun topSlabAndZero() {
        // 800 units: 2,244 + 2,891 + 3,310 + 3,799 + 4,020 + 4,162 + 4,276 + 100 x 47.69 = 4,769 -> 29,471.
        val o = run(mapOf("prev" to "0", "curr" to "800", "gst" to "0", "duty" to "0", "tv" to "0"))
        assertEquals("Rs 29,471", o.items[0].second); assertEquals("Already in the top slab", o.items[8].second)
        assertEquals(listOf("Over 700", "47.69", "100", "4,769.00"), o.rows.last())
        val z = run(mapOf("curr" to "12450"))
        assertEquals("Rs 35", z.items[0].second); assertEquals("—", z.items[7].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("curr" to "12000")) }
        assertTrue(e.message!!.contains("lower than the previous"))
        assertThrows(InputError::class.java) { run(mapOf("curr" to "12700.5")) }
        assertThrows(InputError::class.java) { run(mapOf("fpa" to "-40")) }
        assertThrows(InputError::class.java) { parseSlabs("100 22.44\n200 28.91") }
        assertThrows(InputError::class.java) { parseSlabs("200 22.44\n100 28.91\nabove 30") }
        assertThrows(InputError::class.java) { parseSlabs("100 cheap\nabove 30") }
        assertThrows(InputError::class.java) { run(mapOf("gst" to "abc")) }
    }
}
