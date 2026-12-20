package com.smallapps.caloriesburnedestimator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun formula() { assertEquals(301.0, kcal(4.3, 70.0, 60.0), 1e-9); assertEquals(288.0, kcal(4.8, 60.0, 60.0), 1e-9) }
    @Test fun output() {
        // Brisk walk 4.3 MET * 70 kg * 0.5 h = 150.5 kcal, 301 an hour.
        val o = spec.compute(spec.defaults())
        assertEquals("151 kcal", o.items[0].second); assertEquals("301 kcal", o.items[1].second); assertEquals("4.3", o.items[2].second)
        assertEquals(ACTIVITIES.size, o.rows.size); assertEquals("Skipping rope", o.rows[0][0])
    }
    @Test fun running() {
        // 9.8 * 80 * 0.75 = 588; above resting 8.8 * 80 * 0.75 = 528.
        val o = spec.compute(mapOf("act" to "Running (10 km/h)", "kg" to "80", "min" to "45"))
        assertEquals("588 kcal", o.items[0].second); assertEquals("528 kcal", o.items[3].second)
        // 100 kcal at 9.8 x 80 / 60 = 13.07 kcal a minute takes 7.65 minutes, shown as 8.
        assertEquals("8 min", o.items[4].second)
        // Compendium 2011 values: fast stair climbing 8.8 MET, general dancing 7.8: 7.8 x 50 kg x 1 h = 390 kcal.
        assertEquals("390 kcal", spec.compute(mapOf("act" to "Dancing, general (folk, disco)", "kg" to "50", "min" to "60")).items[0].second)
        assertEquals(8.8, ACTIVITIES["Climbing stairs, fast"]!!, 0.0)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("min" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("kg" to "5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("act" to "Flying")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("min" to "601")) } // over 10 hours
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("kg" to "seventy")) }
        assertTrue(e.message!!.contains("Weight"))
    }
}
