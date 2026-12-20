package com.smallapps.weddingexpensetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val d = spec.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Costs add to 2,510,000 against a 2,500,000 budget; paid 200k + 150k + 320k + 250k + 50k + 30k = 1,000,000.
        val o = spec.compute(d)
        assertEquals("2,510,000 of 2,500,000", o.items[0].second); assertEquals("1,000,000", o.items[1].second); assertEquals("1,510,000", o.items[2].second)
        assertEquals("Over by 10,000", o.items[3].second); assertEquals("Venue (barat)", o.rows[0][0]); assertEquals(4, o.items.size)
    }
    @Test fun under() { assertEquals("490,000", spec.compute(d + ("budget" to "3000000")).items[3].second) }
    @Test fun countdown() {
        // 90 days = 13 weeks (rounded up); 1,510,000 / 13 = 116,154 a week.
        val o = spec.compute(d + ("date" to "2027-03-16")); assertEquals("90", o.items[4].second); assertEquals("116,154", o.items[5].second)
        assertEquals("Already passed", spec.compute(d + ("date" to "2026-12-01")).items[4].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(d + ("costs" to "Dress, 100, 200")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("costs" to "")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("date" to "next spring")) }
    }

    @Test fun groupedAmountsAreRead() {
        // The default items written with lakh grouping give the same totals as without commas.
        val grouped = "Venue (barat), 6,50,000, 2,00,000\nVenue (walima), 5,50,000, 1,50,000\nCatering extra dishes, 1,80,000, 0\nBridal dress, 3,20,000, 3,20,000\n" +
            "Jewellery, 4,50,000, 2,50,000\nPhotography, 1,50,000, 50,000\nCards and gifts, 90,000, 30,000\nDecor and lights, 1,20,000, 0"
        val o = spec.compute(d + mapOf("costs" to grouped, "budget" to "25,00,000"))
        assertEquals("2,510,000 of 2,500,000", o.items[0].second); assertEquals("1,000,000", o.items[1].second)
        assertEquals(spec.compute(d).items, o.items); assertEquals(spec.compute(d).rows, o.rows)
    }
}
