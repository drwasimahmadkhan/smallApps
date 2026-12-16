package com.smallapps.weightlossgoal

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    @Test fun plan10kg() { val p = plan(85.0, 75.0, 0.5, LocalDate.of(2026, 1, 1)); assertEquals(20.0, p.weeks, 1e-9); assertEquals(LocalDate.of(2026, 5, 21), p.target); assertEquals(550.0, p.dailyDeficit, 1e-9) }
    @Test fun goalHigher() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("goal" to "90")) } }
    @Test fun rows() { val s = buildSpec(); val o = s.compute(s.defaults() + ("start" to "2026-01-01")); assertEquals(20, o.rows.size); assertEquals("75.0", o.rows.last()[2]) }
}
