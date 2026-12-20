package com.smallapps.homeinventorymobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun depreciation() {
        // 85,000 at 10% a year for exactly 2 years: 85,000 x 0.9 x 0.9 = 68,850.
        assertEquals(68850.0, worthNow(85000.0, 10.0, LocalDate.parse("2024-12-16"), today), 1e-6)
        // 18 whole months = 1.5 years: 100,000 x 0.9^1.5 = 100,000 x 0.853815 = 85,381.5.
        assertEquals(85381.5, worthNow(100000.0, 10.0, LocalDate.parse("2025-06-16"), today), 0.05)
        // A partial month does not count: 16 Nov to 15 Dec is 0 whole months.
        assertEquals(5000.0, worthNow(5000.0, 50.0, LocalDate.parse("2026-11-17"), today), 1e-9)
    }

    @Test fun defaults() {
        // TV 145,000 x 0.81 = 117,450; fridge 36 months 120,000 x 0.729 = 87,480; gold 0% = 900,000; laptop 1 year at 25% = 135,000;
        // AC 165,000 x 0.9^1.5 = 140,879.47; motorcycle 2 years at 15%: 230,000 x 0.7225 = 166,175. Total 1,546,984.47.
        val o = run()
        assertEquals("Rs 1,546,984", o.items[0].second)
        assertEquals("Rs 1,740,000 for 6 items", o.items[1].second)
        assertEquals("Short by Rs 346,984", o.items[2].second)
        assertEquals("Bedroom 1,040,879, Porch 166,175, Study 135,000, Lounge 117,450, Kitchen 87,480", o.items[3].second)
        assertEquals("Laptop", o.items[4].second)
        assertEquals(listOf("Gold set (2 tola)", "Bedroom", "2022-05-01", "900,000", "900,000", "jeweller bill"), o.rows[0])
        assertEquals(listOf("Refrigerator", "Kitchen", "2023-12-01", "120,000", "87,480", "receipt"), o.rows[5])
    }

    @Test fun insuranceCases() {
        assertEquals("Not insured", run(mapOf("insured" to "0")).items[2].second)
        assertEquals("Covered, with Rs 453,016 to spare", run(mapOf("insured" to "2000000")).items[2].second)
        // With no yearly loss everything is worth what was paid.
        assertEquals("Rs 1,740,000", run(mapOf("rate" to "0", "list" to "TV, Lounge, 145000, 2024-12-16\nFridge, Kitchen, 120000, 2023-12-01\nGold, Bedroom, 900000, 2022-05-01\nLaptop, Study, 180000, 2025-12-16\nAC, Bedroom, 165000, 2025-06-16\nBike, Porch, 230000, 2024-12-16")).items[0].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseItems("TV, Lounge, 145000", today) }
        assertTrue(e.message!!.contains("date bought"))
        assertThrows(InputError::class.java) { parseItems("TV, Lounge, abc, 2024-01-01", today) }
        assertThrows(InputError::class.java) { parseItems("TV, Lounge, 0, 2024-01-01", today) }
        assertThrows(InputError::class.java) { parseItems("TV, Lounge, 1000, 2027-01-01", today) }
        assertThrows(InputError::class.java) { parseItems("TV, Lounge, 1000, 2024-01-01, 120%", today) }
        assertThrows(InputError::class.java) { parseItems("TV, Lounge, 1000, 2024-01-01, 5%, 10%", today) }
        assertThrows(InputError::class.java) { run(mapOf("insured" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("list" to "")) }
    }

    @Test fun groupedPriceIsRead() {
        val v = parseItems("LED TV, Lounge, 1,45,000, 2024-12-16, 10%, bill in drawer", today)[0]
        assertEquals(145000.0, v.paid, 0.0); assertEquals(10.0, v.rate!!, 0.0); assertEquals("bill in drawer", v.proof)
    }
}
