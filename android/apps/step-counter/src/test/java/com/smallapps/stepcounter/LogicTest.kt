package com.smallapps.stepcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    /** Feeds [seconds] of a vertical bounce of [amp] m/s² at [hz] on top of gravity, sampled every [stepMs]. */
    private fun simulate(hz: Double, amp: Double, seconds: Int, stepMs: Long): Int {
        val d = StepDetector()
        var t = 0L
        while (t <= seconds * 1000L) {
            val a = 9.81 + amp * Math.sin(2 * Math.PI * hz * t / 1000.0)
            d.feed(t, 0.3, 0.4, a)
            t += stepMs
        }
        return d.steps
    }

    @Test fun findsStepsInAcceleration() {
        // Walking: 2 steps a second for 10 s = 20 steps, whether sampled 50 or 100 times a second.
        assertEquals(20, simulate(2.0, 3.0, 10, 20))
        assertEquals(20, simulate(2.0, 3.0, 10, 10))
        // Standing still, and a 20 Hz buzz (smoothing leaves about 15% of it, 0.45 < 1 m/s²): no steps.
        assertEquals(0, simulate(2.0, 0.0, 10, 20))
        assertEquals(0, simulate(20.0, 3.0, 10, 20))
        // A gentle sway under the 1 m/s² threshold is not walking.
        assertEquals(0, simulate(1.0, 0.8, 10, 20))
    }

    @Test fun walkByHand() {
        // 6000 steps x 0.70 m = 4.20 km in 50 min = 84 m/min = 5.04 km/h; 50 / 4.2 = 11.905 min/km = 11:54.
        // ACSM walking: VO2 = 0.1 x 84 + 3.5 = 11.9 mL/kg/min; x 70 kg x 50 min = 41.65 L x 5 = 208 kcal;
        // above resting: 8.4 x 70 x 50 / 1000 x 5 = 147 kcal.
        val o = run()
        assertEquals("4.20 km", o.items[0].second)
        assertEquals("4,000 (60% done)", o.items[1].second)
        assertEquals("5.04 km/h", o.items[2].second)
        assertEquals("11:54 per km", o.items[3].second)
        assertEquals("120", o.items[4].second)
        assertEquals("208 kcal", o.items[5].second)
        assertEquals("147 kcal", o.items[6].second)
    }

    @Test fun runningUsesTheRunningEquation() {
        // 9000 x 1.00 m = 9 km in 45 min = 200 m/min (12 km/h, 5:00 per km): VO2 = 0.2 x 200 + 3.5 = 43.5;
        // 43.5 x 70 x 45 / 1000 x 5 = 685 kcal; above resting 40 x 70 x 45 / 1000 x 5 = 630 kcal.
        val o = run(mapOf("steps" to "9000", "stride" to "100", "minutes" to "45"))
        assertEquals("12.00 km/h", o.items[2].second); assertEquals("5:00 per km", o.items[3].second)
        assertEquals("685 kcal", o.items[5].second); assertEquals("630 kcal", o.items[6].second)
        assertEquals("Goal reached (100%)", run(mapOf("steps" to "10000")).items[1].second)
        assertEquals("—", run(mapOf("steps" to "0")).items[3].second)
        assertTrue(run(mapOf("minutes" to "35")).note.contains("rough")) // 4200 m / 35 min = 120 m/min: between the two equations
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("minutes" to "0")) }
        assertTrue(e.message!!.contains("greater than 0"))
        assertThrows(InputError::class.java) { run(mapOf("steps" to "6000.5")) }
        assertThrows(InputError::class.java) { run(mapOf("steps" to "-10")) }
        assertThrows(InputError::class.java) { run(mapOf("stride" to "7")) }
        assertThrows(InputError::class.java) { run(mapOf("weight" to "seventy")) }
        assertThrows(InputError::class.java) { run(mapOf("steps" to "1e9")) }
    }
}
