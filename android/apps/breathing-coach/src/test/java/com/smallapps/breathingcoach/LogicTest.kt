package com.smallapps.breathingcoach

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun boxBreathingDefaults() {
        // 4+4+4+4 = 16 s a breath, 60/16 = 3.75 a minute. 180 s / 16 = 11.25 -> 11 breaths = 176 s = 2 min 56 s.
        // 11 × 4 = 44 s in, 11 × 8 = 88 s holding, 44 s out.
        val o = run()
        assertEquals("16 s (4 in, 4 hold, 4 out, 4 hold)", o.items[0].second)
        assertEquals("3.8", o.items[1].second)
        assertEquals("In 3 minutes" to "11 full breaths, 2 min 56 s in all", o.items[2])
        assertEquals("44 s / 1 min 28 s / 44 s", o.items[3].second)
        assertEquals(4, o.rows.size)
    }

    @Test fun relaxing478AndCustom() {
        // 4 + 7 + 8 = 19 s, 60/19 = 3.16 a minute; 180/19 = 9.47 -> 9 breaths = 171 s; in 36 s, hold 63 s, out 72 s.
        val o = run(mapOf("preset" to "Relaxing breath 4-7-8"))
        assertEquals("19 s (4 in, 7 hold, 8 out)", o.items[0].second)
        assertEquals("3.2", o.items[1].second)
        assertEquals("9 full breaths, 2 min 51 s in all", o.items[2].second)
        assertEquals("36 s / 1 min 3 s / 1 min 12 s", o.items[3].second)
        assertEquals(3, o.rows.size) // no hold after breathing out
        // Own pattern 3.5 in, 6.5 out: 10 s, 6 a minute; 1 minute = 6 breaths.
        val c = run(mapOf("preset" to "My own seconds below", "inhale" to "3.5", "exhale" to "6.5", "minutes" to "1"))
        assertEquals("10 s (3.5 in, 6.5 out)", c.items[0].second)
        assertEquals("6.0", c.items[1].second)
        assertEquals("In 1 minute" to "6 full breaths, 1 min in all", c.items[2])
    }

    @Test fun momentsThroughABreath() {
        val p = Pattern(4000, 7000, 8000, 0)
        assertEquals(Moment(Step.IN, 1, 2, 0.5), momentAt(p, 2000))
        assertEquals(Moment(Step.HOLD_IN, 1, 7, 1.0), momentAt(p, 4000))
        assertEquals(Moment(Step.OUT, 1, 8, 1.0), momentAt(p, 11000))
        assertEquals(Moment(Step.OUT, 1, 4, 0.5), momentAt(p, 15000))
        assertEquals(Moment(Step.IN, 2, 4, 0.0), momentAt(p, 19000))
        assertEquals(Moment(Step.HOLD_OUT, 1, 3, 0.0), momentAt(Pattern(4000, 4000, 4000, 4000), 13000))
        assertEquals(Moment(Step.IN, 1, 1, 0.75), momentAt(Pattern(4000, 4000, 4000, 4000), 3000))
        assertEquals(1, breathsIn(Pattern(30000, 30000, 0, 0), 0)) // never zero breaths
    }

    @Test fun evenBreathing() {
        // 5.5 + 5.5 = 11 s, 60/11 = 5.45 a minute; 180/11 = 16.4 -> 16 breaths = 176 s, 88 s in and 88 s out.
        val o = run(mapOf("preset" to "Even breath 5.5-5.5"))
        assertEquals("11 s (5.5 in, 5.5 out)", o.items[0].second)
        assertEquals("5.5", o.items[1].second)
        assertEquals("1 min 28 s / 0 s / 1 min 28 s", o.items[3].second)
    }

    @Test fun badInputIsRefused() {
        val own = mapOf("preset" to "My own seconds below")
        val e = assertThrows(InputError::class.java) { run(own + ("inhale" to "0")) }
        assertTrue(e.message!!.contains("at least 1"))
        assertThrows(InputError::class.java) { run(own + ("hold1" to "abc")) }
        assertThrows(InputError::class.java) { run(own + mapOf("inhale" to "30", "hold1" to "30", "exhale" to "30")) }
        assertThrows(InputError::class.java) { run(mapOf("minutes" to "0")) }
    }
}
