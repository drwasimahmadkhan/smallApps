package com.smallapps.shoppingpricecompare

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun multipack() { assertEquals(1200.0, parseOffers("A, 100, 3x400\nB, 1, 1")[0].qty, 1e-9); assertEquals(1500.0, parseSize("1.5kg", 1.0, "s"), 1e-9) }
    @Test fun best() {
        // 180/400 g = 450/kg, 420/1000 g = 420/kg, 520/1200 g = 433.33/kg; best saves 1 - 420/450 = 6.7%.
        val o = spec.compute(spec.defaults())
        assertEquals("Large pack", o.items[0].second); assertEquals("420.00", o.items[1].second); assertEquals("7%", o.items[2].second)
        assertEquals(listOf("Multi-pack", "433.33", "+3%"), o.rows[1]); assertEquals(listOf("Small pack", "450.00", "+7%"), o.rows[2])
    }
    @Test fun mixedUnits() {
        // 450 for 1.5 kg = 300/kg beats 160 for 500 g = 320/kg.
        val o = spec.compute(mapOf("items" to "Rice A, 450, 1.5kg\nRice B, 160, 500g", "unit" to "g / ml")); assertEquals("Rice A", o.items[0].second); assertEquals("300.00", o.items[1].second)
        assertEquals("320.00", spec.compute(mapOf("items" to "A, 300, 1\nB, 160, 500g", "unit" to "kg / litre")).rows[1][1])
    }
    @Test fun pieces() { val o = spec.compute(mapOf("items" to "Eggs 12, 420, 12\nEggs 30, 990, 30", "unit" to "pieces")); assertEquals("Eggs 30", o.items[0].second); assertEquals("33.00", o.items[1].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseOffers("A, 100, 1") }
        assertThrows(InputError::class.java) { parseOffers("A, 100, 0\nB, 5, 1") }
        assertThrows(InputError::class.java) { parseOffers("A, 100, big\nB, 5, 1") }
    }

    @Test fun groupedPriceAndSizeAreRead() {
        // "1,250" and "1,000" used to split the line into five parts, so it was refused.
        val l = parseOffers("Brand A, 1,250, 1,000\nBrand B, 450, 400")
        val o = l.first { it.name == "Brand A" }
        assertEquals(1250.0, o.price, 0.0); assertEquals(1000.0, o.qty, 0.0); assertEquals(1.25, o.perUnit, 1e-12)
    }

    @Test fun attaBags() {
        // 10 kg for 1,150 = 115 a kg; 5 kg for 600 = 120 a kg. The big bag saves 1 - 115/120 = 4.2%; the small one costs 120/115 - 1 = 4.3% more.
        val o = spec.compute(mapOf("items" to "Atta 10 kg, 1,150, 10\nAtta 5 kg, 600, 5", "unit" to "kg / litre"))
        assertEquals("Atta 10 kg", o.items[0].second); assertEquals("115.00", o.items[1].second); assertEquals("4%", o.items[2].second)
        assertEquals(listOf("Atta 5 kg", "120.00", "+4%"), o.rows[1])
        // Eggs by the piece: a tray of 30 for 990 = 33 each beats 12 for 420 = 35 each; "12 pcs" is read as 12.
        assertEquals("33.00", spec.compute(mapOf("items" to "Dozen, 420, 12 pcs\nTray, 990, 30", "unit" to "pieces")).items[1].second)
    }
    @Test fun countsAndWeightsDoNotMix() {
        // Comparing 12 eggs with a 500 g pack used to divide by 12 and 500 as if they were the same unit.
        assertEquals("Size on line 2 has a weight or volume, but sizes are set to pieces. Choose g / ml or kg / litre.",
            assertThrows(InputError::class.java) { spec.compute(mapOf("items" to "Eggs, 420, 12\nPaneer, 600, 500g", "unit" to "pieces")) }.message)
        assertThrows(InputError::class.java) { spec.compute(mapOf("items" to "Eggs, 420, 12 pcs\nMilk, 220, 1000", "unit" to "g / ml")) }
        assertThrows(InputError::class.java) { parseOffers("A, 100, 0.0001\nB, 5, 1") }
    }
}
