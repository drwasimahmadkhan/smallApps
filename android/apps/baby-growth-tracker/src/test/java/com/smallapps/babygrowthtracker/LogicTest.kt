package com.smallapps.babygrowthtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)

    // WHO published SD tables (rounded to 0.1): boys' weight at birth -2 SD 2.5 kg, +2 SD 4.4 kg; girls' weight at 6 months 5.7 and 9.3 kg;
    // boys' length at 12 months 71.0 and 80.5 cm; girls' length at 12 months 68.9 and 79.2 cm.
    @Test fun matchesWhoSdTables() {
        assertEquals(2.5, valueAt(BOY_WEIGHT[0], -2.0), 0.05); assertEquals(4.4, valueAt(BOY_WEIGHT[0], 2.0), 0.05)
        assertEquals(5.7, valueAt(GIRL_WEIGHT[6], -2.0), 0.05); assertEquals(9.3, valueAt(GIRL_WEIGHT[6], 2.0), 0.05)
        assertEquals(71.0, valueAt(BOY_LENGTH[12], -2.0), 0.05); assertEquals(80.5, valueAt(BOY_LENGTH[12], 2.0), 0.05)
        assertEquals(68.9, valueAt(GIRL_LENGTH[12], -2.0), 0.05); assertEquals(79.2, valueAt(GIRL_LENGTH[12], 2.0), 0.05)
    }

    @Test fun zScoresAndPercentiles() {
        assertEquals(0.0, zScore(BOY_WEIGHT[6], 7.9340), 1e-9) // the median is z = 0, percentile 50
        assertEquals(-2.0, zScore(BOY_WEIGHT[0], valueAt(BOY_WEIGHT[0], -2.0)), 1e-9)
        assertEquals("2.3", percentile(-2.0)); assertEquals("50", percentile(0.0)); assertEquals("97.7", percentile(2.0)); assertEquals("below 0.1", percentile(-3.5))
        assertEquals(0.975, normalCdf(1.96), 1e-4); assertEquals(0.1587, normalCdf(-1.0), 1e-4)
        // Restricted rule below -3 SD: a 1.9 kg newborn boy; SD3 = 2.0803, SD2 = 2.4593, so z = -3 + (1.9 - 2.0803) / 0.3790 = -3.476.
        assertEquals(-3.476, zScore(BOY_WEIGHT[0], 1.9), 0.001)
    }

    // Defaults (girl born 1 Jun 2026), worked out separately with the same WHO LMS values:
    // birth 3.2 kg: z = ((3.2/3.2322)^0.3809 - 1) / (0.3809 x 0.14171) = -0.07, percentile 47; 49.1 cm: z = -0.03, percentile 49.
    // 1 Dec 2026 is 183 days = 6.01 months: 7.3 kg is z = -0.00 (percentile 50), 65.7 cm z = -0.02 (49). Gain 1.5 kg in 91 days = 16 g a day.
    @Test fun defaults() {
        val o = run()
        assertEquals(listOf("2026-06-01", "0 weeks", "3.2", "47", "-0.07", "49.1", "49", "-0.03"), o.rows[0])
        assertEquals(listOf("2026-12-01", "26 weeks (6.0 months)", "7.3", "50", "0.00", "65.7", "49", "-0.02"), o.rows[3])
        assertEquals("7.3 kg at 26 weeks (6.0 months): percentile 50, normal range", o.items[0].second)
        assertEquals("16 g a day", o.items[2].second); assertEquals("7.30 kg", o.items[3].second)
        assertEquals("WHO median weight at the latest visit's age", o.items[3].first)
        assertTrue(o.note.startsWith("WHO Child Growth Standards (2006)"))
    }

    @Test fun correctedAgeAndFlags() {
        // Born 4 weeks early on 1 Jun: on 29 Jun the corrected age is 0, so a 3.2 kg girl compares with newborns (percentile 47).
        val o = run(mapOf("early" to "4", "visits" to "2026-06-29, 3.2"))
        assertEquals("0 weeks", o.rows[0][1]); assertEquals("47", o.rows[0][3]); assertEquals("No length entered", o.items[1].second)
        val small = run(mapOf("sex" to "Boy", "visits" to "2026-06-01, 2.3, 44"))
        assertTrue(small.items[0].second.endsWith("underweight")); assertTrue(small.items[1].second.endsWith("severely short"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("visits" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("visits" to "2026-06-01, 0.2")) }
        assertThrows(InputError::class.java) { run(mapOf("visits" to "2027-07-01, 10")) } // past 12 months
        assertThrows(InputError::class.java) { run(mapOf("visits" to "2026-05-01, 3")) } // before birth
        assertThrows(InputError::class.java) { run(mapOf("early" to "4", "visits" to "2026-06-15, 3")) } // before the due date
        assertThrows(InputError::class.java) { run(mapOf("visits" to "2026-07-01, 4\n2026-07-01, 4.1")) }
        // Grams written with a grouping comma are read as one number and refused with a hint, not split into 3 and 200.
        val g = assertThrows(InputError::class.java) { run(mapOf("visits" to "2026-06-01, 3,200, 49")) }
        assertEquals("Line 1: write the weight in kg, like 3.2 for 3,200 grams.", g.message)
        val e = assertThrows(InputError::class.java) { run(mapOf("visits" to "2026-07-01, four")) }
        assertEquals("Enter a valid number for Weight on line 1.", e.message)
    }
}
