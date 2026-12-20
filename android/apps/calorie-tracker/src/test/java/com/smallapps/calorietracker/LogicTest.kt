package com.smallapps.calorietracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    // Breakfast 300 + 2*78 + 90 = 546, lunch 240 + 230 + 40 = 510, dinner 670, snacks 95 + 4*35 = 235 -> 1,961.
    @Test fun defaults() {
        val o = spec.compute(spec.defaults())
        assertEquals("1,961 kcal", o.items[0].second); assertEquals("Left" to "39 kcal", o.items[2]); assertEquals("98%", o.items[3].second)
        assertEquals(listOf("Breakfast", "546", "28%"), o.rows[0]); assertEquals(listOf("Dinner", "670", "34%"), o.rows[2])
        // Biggest single item: karahi 420 beats paratha 300, rice 250 and 2 roti = 240.
        assertEquals("Chicken karahi (dinner), 420 kcal", o.items[4].second)
    }
    @Test fun over() { val o = spec.compute(spec.defaults() + ("goal" to "1500")); assertEquals("Over" to "461 kcal", o.items[2]); assertEquals("131%", o.items[3].second) }
    @Test fun twoParts() { val f = parseFoods("Lunch, 650\nNaan, 1.5, 260"); assertEquals(650.0, f[0].kcal, 0.0); assertEquals(1.5, f[1].qty, 0.0); assertEquals("Lunch", f[0].name) }
    @Test fun emptyDay() {
        val o = spec.compute(mapOf("goal" to "1800", "breakfast" to "", "lunch" to "", "dinner" to "", "snacks" to ""))
        assertEquals("0 kcal", o.items[0].second); assertEquals("1,800 kcal", o.items[2].second); assertEquals("—", o.rows[0][2])
        assertEquals("Nothing logged", o.items[4].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseFoods("Roti 2 120") }
        assertThrows(InputError::class.java) { parseFoods("Roti, 0, 120") }
        assertThrows(InputError::class.java) { parseFoods("Roti, 1, -5") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goal" to "0")) }
        // The message names the meal box, not just the line number.
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("dinner" to "Rice, 1, 250\nKarahi, 1, lots")) }
        assertEquals("Enter a valid number for the calories in Dinner, line 2.", e.message)
        val c = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("lunch" to "Chicken, karahi, 1, 420")) }
        assertTrue(c.message!!.startsWith("Lunch, line 1:"))
        assertThrows(InputError::class.java) { parseFoods("Roti, 1,5, 120") } // a decimal comma is refused, not read as 15
    }

    @Test fun groupedCaloriesAreRead() {
        // "Biryani plate, 1,200" used to split into 1 and 200 and was read as one plate of 200 kcal.
        val f = parseFoods("Biryani plate, 1,200\nWedding feast, 2, 1,450")
        assertEquals(1.0, f[0].qty, 0.0); assertEquals(1200.0, f[0].kcal, 0.0)
        assertEquals(2.0, f[1].qty, 0.0); assertEquals(1450.0, f[1].kcal, 0.0)
    }
}
