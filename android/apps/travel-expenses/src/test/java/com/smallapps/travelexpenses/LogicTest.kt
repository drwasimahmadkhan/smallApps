package com.smallapps.travelexpenses

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun defaults() {
        // Murree 9,000 + 24,000 + 11,500 = 44,500 of 50,000 -> 5,500 left, 11,125 each for 4.
        // Umrah 380,000 + (4,200 + 1,300 + 900) SAR x 75 = 380,000 + 480,000 = 860,000 of 800,000 -> 60,000 over, 430,000 each.
        val o = s.compute(s.defaults())
        assertEquals("904,500", o.items[0].second); assertEquals("Umrah (60,000)", o.items[1].second)
        assertEquals("Umrah (860,000)", o.items[2].second); assertEquals("Tickets (380,000)", o.items[3].second)
        assertEquals(listOf("Murree", "44,500", "50,000", "5,500 left", "11,125", "Hotel 24,000"), o.rows[0])
        assertEquals(listOf("Umrah", "860,000", "800,000", "60,000 over", "430,000", "Tickets 380,000"), o.rows[1])
        // Hotel 24,000 + 315,000 = 339,000 of 904,500 = 37%; Travel 9,000 = 1%.
        assertEquals(true, o.text!!.contains("Hotel: 339,000 (37%)")); assertEquals(true, o.text!!.endsWith("Travel: 9,000 (1%)"))
    }
    @Test fun amounts() {
        val r = mapOf("SAR" to 75.0, "AED" to 76.0)
        assertEquals(24000.0, toRupees("24,000", r, 1), 0.0); assertEquals(500.0, toRupees("Rs. 500", r, 1), 0.0)
        assertEquals(760.0, toRupees("10 aed", r, 1), 0.0); assertEquals(150.0, toRupees("SAR 2", r, 1), 0.0)
    }
    @Test fun plannedTrip() {
        val o = s.compute(mapOf("spend" to "", "budgets" to "Hunza, 120000, 3", "rates" to ""))
        assertEquals(listOf("Hunza", "0", "120,000", "120,000 left", "0", "—"), o.rows[0]); assertEquals("—", o.items[2].second); assertEquals(null, o.text)
    }
    @Test fun duplicatesRejected() {
        val r = assertThrows(InputError::class.java) { parseRates("SAR, 75\nsar, 80") }
        assertTrue(r.message!!.contains("SAR"))
        assertEquals(mapOf("SAR" to 75.0), parseRates("sar, 75"))
        val b = assertThrows(InputError::class.java) { s.compute(s.defaults() + ("budgets" to "Murree, 50000, 4\nmurree, 60000, 4")) }
        assertTrue(b.message!!.contains("listed twice"))
    }
    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { toRupees("USD 20", mapOf("SAR" to 75.0), 3) }
        assertEquals("Line 3 uses USD. Add its rupee rate, like \"USD, 75\".", e.message)
        assertThrows(InputError::class.java) { toRupees("-50", emptyMap(), 1) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("spend" to "Murree, 500")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("budgets" to "Murree, 50000, 0")) }
        assertThrows(InputError::class.java) { s.compute(mapOf("spend" to "", "budgets" to "", "rates" to "")) }
        assertThrows(InputError::class.java) { parseRates("Riyal, 75") }
    }

    @Test fun groupedBudgetsAndRatesAreRead() {
        assertEquals(1250.0, parseRates("KWD, 1,250")["KWD"]!!, 0.0)
        // The default budgets written as 50,000 and 8,00,000 give the same result as without commas.
        val o = s.compute(s.defaults() + ("budgets" to "Murree, 50,000, 4\nUmrah, 8,00,000, 2"))
        assertEquals(listOf("Murree", "44,500", "50,000", "5,500 left", "11,125", "Hotel 24,000"), o.rows[0])
        assertEquals(s.compute(s.defaults()).items, o.items); assertEquals(s.compute(s.defaults()).rows, o.rows)
    }
}
