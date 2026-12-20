package com.smallapps.speedometergps

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun haversineByHand() {
        // One degree of a great circle = 2π × 6,371,008.8 m / 360 = 111,195.08 m; 0.001° = 111.195 m.
        assertEquals(111195.08, distanceM(0.0, 0.0, 1.0, 0.0), 0.01)
        assertEquals(111.195, distanceM(0.0, 0.0, 0.0, 0.001), 0.001)
        // A quarter of the equator: π/2 × 6,371,008.8 = 10,007,557 m.
        assertEquals(10007557.0, distanceM(0.0, 0.0, 0.0, 90.0), 1.0)
        // At 60° north a degree of longitude is half as long (cos 60° = 0.5), for a short hop: 55.6 m per 0.001°.
        assertEquals(55.6, distanceM(60.0, 10.0, 60.0, 10.001), 0.05)
        assertEquals(0.0, distanceM(31.5, 74.3, 31.5, 74.3), 0.0)
        // Units: 1 m/s = 3.6 km/h = 2.2369 mph = 1.9438 knots.
        assertEquals(2.2369, Units.MPH.factor, 0.0001)
        assertEquals(1.9438, Units.KNOTS.factor, 0.0001)
    }

    @Test fun tripFromFixesWithoutDopplerSpeed() {
        // Ten readings 5 s apart, each 0.001° further east on the equator: 111.195 m / 5 s = 22.24 m/s = 80.06 km/h.
        val t = Trip()
        val speeds = (0..9).map { i -> t.add(Fix(0.0, 0.001 * i, 5000L * i, null, 5.0)) }
        assertEquals(0.0, speeds[0]!!, 0.0)
        assertEquals(80.06, speeds[9]!! * 3.6, 0.01)
        assertEquals(1000.76, t.distanceM, 0.01) // 9 steps × 111.195 m
        assertEquals(45_000L, t.movingMs)
        assertEquals(80.06, t.averageMps * 3.6, 0.01)
        assertEquals(80.06, t.maxMps * 3.6, 0.01)
        // After a pause (the app was closed), a far-away reading is not counted as a straight line.
        t.pause()
        t.add(Fix(0.0, 0.5, 100_000L, null, 5.0))
        assertEquals(1000.76, t.distanceM, 0.01)
    }

    @Test fun standingStillAndGlitches() {
        // GPS wander of 2.2 m with ±8 m accuracy and a Doppler speed of 0: no distance, no moving time.
        val t = Trip()
        for (i in 0 until 20) assertEquals(0.0, t.add(Fix(if (i % 2 == 0) 0.0 else 0.00002, 0.0, 1000L * i, 0.0, 8.0))!!, 0.0)
        assertEquals(0.0, t.distanceM, 0.0)
        assertEquals(0L, t.movingMs)
        // A jump of 11 km in 1 s is skipped, not added.
        t.add(Fix(0.1, 0.0, 20_000L, 0.0, 8.0))
        assertEquals(0.0, t.distanceM, 0.0)
        // Vague, impossible or out-of-order readings are refused.
        assertNull(t.add(Fix(0.1, 0.0, 21_000L, 3.0, 80.0)))
        assertNull(t.add(Fix(0.1, 0.0, 21_000L, 150.0, 5.0)))
        assertNull(t.add(Fix(0.1, 0.0, 19_000L, 3.0, 5.0)))
        // The phone's Doppler speed is shown as given, and the highest is kept: 25 m/s = 90 km/h.
        assertEquals(25.0, t.add(Fix(0.1, 0.0, 22_000L, 25.0, 5.0))!!, 0.0)
        t.add(Fix(0.1, 0.0002, 23_000L, 20.0, 5.0))
        assertEquals(90.0, t.maxMps * 3.6, 1e-9)
    }

    @Test fun tripCalculatorByHand() {
        // 375 km in 4 h 30 min = 83.3 km/h = 51.8 mph; at 120 km/h non-stop: 375 / 120 = 3.125 h = 3 h 8 min.
        val o = run()
        assertEquals("83.3 km/h (51.8 mph)", o.items[0].second)
        assertEquals("3 h 8 min", o.items[1].second)
        assertEquals("36.7 km/h under", o.items[2].second)
        // Speedometer 100 against GPS 95: (100 − 95) / 95 = 5.3% high; at an indicated 120 the real speed is 120 × 95 / 100 = 114.
        assertEquals("Reads 5.3% high (5 km/h at this speed)", o.items[3].second)
        assertEquals("about 114 km/h", o.items[4].second)
        // Minutes work too, and a fast trip breaks the limit on average: 300 km in 120 min = 150 km/h.
        val fast = run(mapOf("distance" to "300", "time" to "120", "dash" to "", "gps" to ""))
        assertEquals("150.0 km/h (93.2 mph)", fast.items[0].second)
        assertTrue(fast.items[2].second.startsWith("30.0 km/h over"))
        assertEquals(3, fast.items.size)
        assertTrue(run(mapOf("dash" to "95", "gps" to "100")).items[3].second.startsWith("Reads 5.0% low"))
        assertEquals("0:42:05", clock(2_525_000L))
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("time" to "4:75")) }
        assertTrue(e.message!!.contains("hours:minutes"))
        assertThrows(InputError::class.java) { run(mapOf("time" to "0:00")) }
        assertThrows(InputError::class.java) { run(mapOf("time" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("distance" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("distance" to "5000", "time" to "60")) }
        assertThrows(InputError::class.java) { run(mapOf("limit" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("gps" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("units" to "furlongs")) }
    }
}
