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
        assertEquals("−2 reps", o.rows[0][4]); assertEquals("-640 kg", o.items[3].second)
        assertEquals("+1 sets", spec.compute(mapOf("today" to "Dips, 4x10", "last" to "Dips, 3x10")).rows[0][4])
    }
    @Test fun noLast() { assertEquals(3, spec.compute(mapOf("today" to "Plank, 3x1, 0", "last" to "")).items.size) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSets("Squat, 4 sets, 80") }
        assertThrows(InputError::class.java) { parseSets("Squat, 4x6, -10") }
        assertThrows(InputError::class.java) { parseSets("") }
    }
}
