package com.smallapps.incometaxcalculatorpk

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    /** Tax year 2026 (July 2025 to June 2026), when a 9% surcharge applied over Rs 10 million. */
    private val year2026 = mapOf("slabs" to "600000 0%\n1200000 1%\n2200000 11%\n3200000 23%\n4100000 30%\nabove 35%", "surcharge" to "9")

    @Test fun taxYear2027() {
        // Fixed amounts, slab by slab: 6,000; +110,000 = 116,000; +20% of 1m = 316,000; +25% of 900,000 = 541,000;
        // +29% of 1.5m = 976,000; +32% of 1.4m = 1,424,000.
        fun tax(yearly: String) = run(mapOf("salary" to yearly, "period" to "Per year")).items[0].second
        assertEquals("Rs 0", tax("600000")); assertEquals("Rs 116,000", tax("2200000")); assertEquals("Rs 316,000", tax("3200000"))
        assertEquals("Rs 541,000", tax("4100000")); assertEquals("Rs 976,000", tax("5600000")); assertEquals("Rs 1,424,000", tax("7000000"))
        // 12,000,000: 1,424,000 + 35% of 5,000,000 = 3,174,000, and no surcharge.
        val o = run(mapOf("salary" to "12,000,000", "period" to "Per year"))
        assertEquals("Rs 3,174,000", o.items[0].second); assertEquals("Rs 264,500", o.items[1].second); assertEquals("35%", o.items[4].second)
        assertEquals(listOf("4,100,000 to 5,600,000", "29%", "1,500,000", "435,000"), o.rows[5])
        assertEquals(listOf("Over 7,000,000", "35%", "5,000,000", "1,750,000"), o.rows.last())
    }

    @Test fun middleSalary() {
        // 150,000 x 12 = 1,800,000. FBR form: Rs 6,000 + 11% of the amount over 1,200,000 = 6,000 + 66,000 = 72,000.
        val o = run(year2026)
        assertEquals("Rs 72,000", run().items[0].second) // the same in tax year 2027
        assertEquals("Rs 72,000", o.items[0].second); assertEquals("Rs 6,000", o.items[1].second)
        assertEquals("Rs 1,800,000", o.items[2].second); assertEquals("4.00%", o.items[3].second)
        assertEquals("11%", o.items[4].second); assertEquals("Rs 144,000", o.items[5].second); assertEquals("Rs 6,000", o.items[6].second)
        assertEquals(listOf("600,000 to 1,200,000", "1%", "600,000", "6,000"), o.rows[1])
        assertEquals(listOf("Over 4,100,000", "35%", "0", "0"), o.rows[5])
    }

    @Test fun highSalaryWithSurcharge() {
        // 12,000,000 a year: 616,000 (tax up to 4.1 million) + 35% of 7,900,000 = 2,765,000 -> 3,381,000;
        // over 10 million, so 9% surcharge = 304,290; total 3,685,290; per month 307,107.5.
        val o = run(year2026 + mapOf("salary" to "12,000,000", "period" to "Per year"))
        assertEquals("Rs 3,685,290", o.items[0].second); assertEquals("Rs 307,108", o.items[1].second)
        assertEquals("30.71%", o.items[3].second)
        assertEquals("35% + 9% surcharge (Rs 304,290)", o.items[4].second)
        assertEquals(listOf("Surcharge", "9% of tax", "", "304,290"), o.rows.last())
    }

    @Test fun limitsAndMidYear() {
        assertEquals("Rs 0", run(mapOf("salary" to "50000")).items[0].second) // 600,000 a year is in the 0% slab
        assertEquals("Rs 6,000", run(mapOf("salary" to "1200000", "period" to "Per year")).items[0].second) // 1% of 600,000
        // 30,000 already deducted, 6 months left: (72,000 - 30,000) / 6 = 7,000 a month.
        assertEquals("Rs 7,000", run(mapOf("deducted" to "30000", "monthsLeft" to "6")).items[6].second)
        assertTrue(run(mapOf("deducted" to "80000")).items[6].second.startsWith("Nothing: Rs 8,000 too much deducted"))
        // Same tax by hand from per-slab parts: 0 + 6,000 + 66,000.
        assertEquals(72000.0, slabTax(1800000.0, parseSlabs("600000 0%\n1200000 1%\nabove 11%")).sumOf { it[3] }, 1e-6)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseSlabs("600000 0%\n1200000 1%") }
        assertTrue(e.message!!.contains("above"))
        assertThrows(InputError::class.java) { parseSlabs("1200000 1%\n600000 0%\nabove 5%") }
        assertThrows(InputError::class.java) { parseSlabs("600000 zero\nabove 5%") }
        assertThrows(InputError::class.java) { parseSlabs("above 5%\n600000 0%") }
        assertThrows(InputError::class.java) { parseSlabs("600000 120%\nabove 5%") }
        assertThrows(InputError::class.java) { run(mapOf("salary" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("salary" to "1.5 lakh")) }
        assertThrows(InputError::class.java) { run(mapOf("monthsLeft" to "13")) }
    }
}
