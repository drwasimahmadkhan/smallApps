package com.smallapps.stopwatchandlaptimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun fourTrackLaps() {
        // By hand: 85.30 + 82.10 + 83.80 + 81.40 = 332.60 s = 5:32.60; average 83.15 s = 1:23.15.
        // Pace per km = lap time x 1000 / 400 = x 2.5: average 207.875 s -> 3:27.88 (half up). Speed = 1.6 km / 332.6 s x 3600 = 17.32 km/h.
        val o = run()
        assertEquals("4 × 400 m = 1.6 km", o.items[0].second)
        assertEquals("5:32.60", o.items[1].second)
        assertEquals("1:23.15", o.items[2].second)
        assertEquals("Lap 4, 1:21.40", o.items[3].second)
        assertEquals("Lap 1, 1:25.30 (0:03.90 slower than the fastest)", o.items[4].second)
        assertEquals("3:27.88 per km", o.items[5].second)
        assertEquals("17.32 km/h", o.items[6].second)
        assertEquals(listOf("1 (slowest)", "1:25.30", "1:25.30", "+0:02.15", "3:33.25"), o.rows[0])
        assertEquals(listOf("2", "1:22.10", "2:47.40", "−0:01.05", "3:25.25"), o.rows[1])
        assertEquals(listOf("4 ★", "1:21.40", "5:32.60", "−0:01.75", "3:23.50"), o.rows[3])
        assertTrue(o.text!!.startsWith("Session,\"400 m repeats\"\nLap,Lap time,Total time,Pace per km\n1,1:25.30,1:25.30,3:33.25\n2,1:22.10,2:47.40,3:25.25"))
    }

    @Test fun splitsGiveTheSameLaps() {
        val s = run(mapOf("kind" to "Split times (running total)", "laps" to "1:25.30\n2:47.40\n4:11.20\n5:32.60", "distance" to "", "format" to "Plain text", "name" to ""))
        assertEquals(listOf("1:25.30", "1:22.10", "1:23.80", "1:21.40"), s.rows.map { it[1] })
        assertEquals("4", s.items[0].second)
        assertEquals(5, s.items.size) // no pace or speed without a distance
        assertEquals(4, s.columns.size)
        assertEquals("Lap 1: 1:25.30 (total 1:25.30)\nLap 2: 1:22.10 (total 2:47.40)\nLap 3: 1:23.80 (total 4:11.20)\nLap 4: 1:21.40 (total 5:32.60)\nTotal 5:32.60, average lap 1:23.15", s.text)
    }

    @Test fun timeFormats() {
        assertEquals(Typed(83_150, 2), parseTime("83.15", "x"))
        assertEquals(Typed(83_000, 0), parseTime("1:23", "x"))
        assertEquals(Typed(3_723_500, 1), parseTime("1:02:03.5", "x"))
        assertEquals(Typed(81_400, 2), parseTime("#4 1:21.40", "x"))
        assertEquals(Typed(81_400, 2), parseTime("Lap 4  1:21.40", "x"))
        assertEquals("1:02:03.5", show(3_723_500, 1))
        assertEquals("0:01", show(1_499, 0)); assertEquals("0:02", show(1_500, 0))
        assertEquals("±0:00.00", show(3, 2, signed = true))
        // Equal laps: no fastest or slowest to name; one lap: nothing to compare.
        val eq = run(mapOf("laps" to "60\n1:00.0", "distance" to ""))
        assertEquals("All laps took the same time", eq.items[3].second)
        assertEquals("1", eq.rows[0][0])
        assertEquals("Only one lap", run(mapOf("laps" to "45.5")).items[4].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("laps" to "1:25.30\nabc")) }
        assertTrue(e.message!!.startsWith("Line 2"))
        assertThrows(InputError::class.java) { run(mapOf("laps" to "")) }
        assertThrows(InputError::class.java) { parseTime("1:5", "x") }       // seconds need two digits
        assertThrows(InputError::class.java) { parseTime("1:75", "x") }      // 75 seconds after a colon
        assertThrows(InputError::class.java) { parseTime("1:23,45", "x") }   // comma for decimals
        assertThrows(InputError::class.java) { parseTime("25:00:00", "x") }  // over 24 hours
        assertThrows(InputError::class.java) { run(mapOf("laps" to "0")) }
        val s = assertThrows(InputError::class.java) { run(mapOf("kind" to "Split times (running total)", "laps" to "1:25\n1:20")) }
        assertTrue(s.message!!.contains("keep growing"))
        assertThrows(InputError::class.java) { run(mapOf("distance" to "-400")) }
        assertThrows(InputError::class.java) { run(mapOf("distance" to "four hundred")) }
    }
}
