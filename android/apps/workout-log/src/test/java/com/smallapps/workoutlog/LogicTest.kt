package com.smallapps.workoutlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("4,860 kg", o.items[0].second); assertEquals("13", o.items[1].second); assertEquals("+135 kg", o.items[3].second)
        assertEquals(listOf("Squat", "4×6", "80", "96.0", "+2.5 kg"), o.rows[0]); assertEquals("New", o.rows[3][4]); assertEquals("—", o.rows[3][3])
    }
    @Test fun epley() = assertEquals(80.0, oneRepMax(60.0, 10), 1e-9)
    @Test fun bad() { assertThrows(InputError::class.java) { parseSets("Squat, 4 sets, 80") } }
}
