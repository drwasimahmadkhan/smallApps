package com.smallapps.caloriesburnedestimator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun formula() = assertEquals(301.0, kcal(4.3, 70.0, 60.0), 1e-9)
    @Test fun output() { val s = buildSpec(); assertEquals("151 kcal", s.compute(s.defaults()).items[0].second) }
    @Test fun badMinutes() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("min" to "0")) } }
}
