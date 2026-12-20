package com.smallapps.workoutlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // 4*6*80 + 3*8*60 + 3*10*50 = 4,860; last time 4*6*77.5 + 1,440 + 3*10*47.5 = 4,725.
        val o = spec.compute(spec.defaults())
        assertEquals("4,860 kg", o.items[0].second); assertEquals("13", o.items[1].second); assertEquals("+135 kg", o.items[3].second)
        assertEquals(listOf("Squat", "4×6", "80", "96.0", "+2.5 kg"), o.rows[0]); assertEquals("Same", o.rows[1][4]); assertEquals("New", o.rows[3][4]); assertEquals("—", o.rows[3][3])
    }
    @Test fun epley() { assertEquals(80.0, oneRepMax(60.0, 10), 1e-9); assertEquals(100.0, oneRepMax(100.0, 1), 1e-9) }
    @Test fun fewerReps() {
        val o = spec.compute(mapOf("today" to "Squat, 4x6, 80", "last" to "squat, 4x8, 80"))
        assertEquals("−2 reps", o.rows[0][4]); assertEquals("−640 kg", o.items[3].second)
        assertEquals("+1 set", spec.compute(mapOf("today" to "Dips, 4x10", "last" to "Dips, 3x10")).rows[0][4])
        assertEquals("−1 rep", spec.compute(mapOf("today" to "Dips, 3x9", "last" to "Dips, 3x10")).rows[0][4])
    }
    @Test fun rampingSetsLineUp() {
        // Warm-up 1x5x60 then 3x5x100 today; last time 1x5x60 then 3x5x95. The working set is +5 kg, not +40 kg against the warm-up.
        // Volume 300 + 1,500 = 1,800 vs 300 + 1,425 = 1,725: +75 kg.
        val o = spec.compute(mapOf("today" to "Squat, 1x5, 60\nSquat, 3x5, 100", "last" to "Squat, 1x5, 60\nSquat, 3x5, 95"))
        assertEquals(listOf("Same", "+5 kg"), o.rows.map { it[4] }); assertEquals("+75 kg", o.items[3].second)
        assertEquals("New", spec.compute(mapOf("today" to "Squat, 1x5, 60\nSquat, 3x5, 100", "last" to "Squat, 1x5, 60")).rows[1][4])
    }

    @Test fun noLast() { assertEquals(3, spec.compute(mapOf("today" to "Plank, 3x1, 0", "last" to "")).items.size) }
    @Test fun tinyChangeIsNotMinusZero() {
        // 1x1x80.25 vs 1x1x80.3: the 0.05 kg drop rounds to nothing, which used to show as "-0 kg".
        assertEquals("Same volume", spec.compute(mapOf("today" to "Curl, 1x1, 80.25", "last" to "Curl, 1x1, 80.3")).items[3].second)
        // 3x5x62.5 = 937.5 vs 3x5x60 = 900: +37.5 kg is kept, not rounded away.
        assertEquals("+37.5 kg", spec.compute(mapOf("today" to "Squat, 3x5, 62.5", "last" to "Squat, 3x5, 60")).items[3].second)
        assertEquals("−0.4 kg", versus(-0.44))
    }

    @Test fun poundsAndRepLimit() {
        // Today 3x10x45 + 3x12x25 = 1,350 + 900 = 2,250 lb; last time 3x10x40 = 1,200, so +1,050 lb. 1RM 45 x (1 + 10/30) = 60; 12 reps is past the Epley range.
        val o = spec.compute(mapOf("today" to "Dumbbell press, 3x10, 45\nCurl, 3x12, 25", "last" to "Dumbbell press, 3x10, 40", "unit" to "lb"))
        assertEquals("2,250 lb", o.items[0].second); assertEquals("+1,050 lb", o.items[3].second)
        assertEquals(listOf("Dumbbell press", "3×10", "45", "60.0", "+5 lb"), o.rows[0]); assertEquals("—", o.rows[1][3])
        assertEquals("lb", o.columns[2])
        assertThrows(InputError::class.java) { parseSets("Squat, 1x1, 1500") }
        assertEquals(1500.0, parseSets("Squat, 1x1, 1500", maxWeight = 2200.0)[0].kg, 0.0)
    }

    @Test fun errorsNameTheBox() {
        val e = assertThrows(InputError::class.java) { spec.compute(mapOf("today" to "Squat, 4x6, 80", "last" to "Squat, 4 sets, 80")) }
        assertTrue(e.message!!.startsWith("Last time, line 1"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSets("Squat, 4 sets, 80") }
        assertThrows(InputError::class.java) { parseSets("Squat, 4x6, -10") }
        assertThrows(InputError::class.java) { parseSets("") }
    }
}
