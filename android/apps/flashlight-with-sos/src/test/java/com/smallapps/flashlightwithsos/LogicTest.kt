package com.smallapps.flashlightwithsos

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun sosTimingByHand() {
        // · · · − − − · · · : on 1+1+1+3+3+3+1+1+1 = 15 units, 8 gaps of 1 unit, then a 7-unit pause = 30 units.
        val p = sosPattern(100)
        assertEquals(18, p.size)
        assertEquals(1500L, onMs(p))
        assertEquals(3000L, totalMs(p))
        assertEquals(Step(true, 300), p[6]) // the first dash
        assertEquals(Step(false, 700), p[17]) // the pause before the next SOS
        assertEquals(4.8, wpm(250), 1e-9) // PARIS: 1,200 / 250 ms
    }

    @Test fun playerPositions() {
        val p = sosPattern(100)
        assertEquals(Position(0, true, 100), positionAt(p, 0))
        assertEquals(Position(1, false, 50), positionAt(p, 150))
        // Three dots and their gaps take 600 ms; 650 ms is 50 ms into the first dash (300 ms).
        assertEquals(Position(6, true, 250), positionAt(p, 650))
        assertEquals(Position(17, false, 1), positionAt(p, 2999))
        assertEquals(Position(0, true, 100), positionAt(p, 3000)) // it repeats
        assertEquals(Position(17, false, 100), positionAt(p, -100))
        // Strobe: 2 a second at 50% is 250 on, 250 off; 3 a second rounds to 333 ms, 167 on.
        assertEquals(listOf(Step(true, 250), Step(false, 250)), strobePattern(2.0, 50.0))
        assertEquals(listOf(Step(true, 167), Step(false, 166)), strobePattern(3.0, 50.0))
        assertEquals(listOf(Step(true, 10), Step(false, 90)), strobePattern(10.0, 10.0))
    }

    @Test fun defaultsByHand() {
        // Unit 250 ms: one SOS = 30 × 250 = 7.5 s; 10 minutes = 600 s / 7.5 = 80 signals; light on 15 / 30 = 50%.
        val o = run()
        assertEquals("7.5 s (30 units)", o.items[0].second)
        assertEquals("80", o.items[1].second)
        assertEquals("50% of the time", o.items[2].second)
        assertEquals("4.8 words a minute (PARIS standard)", o.items[3].second)
        assertEquals("2 a second: 250 ms on, 250 ms off", o.items[4].second)
        assertEquals(listOf("dot ·", "S", "250 ms", "250 ms"), o.rows[0])
        assertEquals(listOf("dash −", "O", "750 ms", "250 ms"), o.rows[3])
        assertEquals(listOf("dot ·", "S", "250 ms", "1750 ms"), o.rows[8])
        // A 400 ms unit: 12 s an SOS, so 5 minutes gives 25.
        assertEquals("25", run(mapOf("unit" to "400", "minutes" to "5")).items[1].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("rate" to "25")) }
        assertTrue(e.message!!.contains("at most 10"))
        assertThrows(InputError::class.java) { run(mapOf("unit" to "20")) }
        assertThrows(InputError::class.java) { run(mapOf("unit" to "250.5")) }
        assertThrows(InputError::class.java) { run(mapOf("duty" to "100")) }
        assertThrows(InputError::class.java) { run(mapOf("minutes" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("minutes" to "ten")) }
        // Too short for even one SOS: a 2-second unit makes it 60 s.
        val short = assertThrows(InputError::class.java) { run(mapOf("unit" to "2000", "minutes" to "0.5")) }
        assertTrue(short.message!!.contains("60 s"))
    }
}
