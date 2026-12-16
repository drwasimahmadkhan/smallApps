package com.smallapps.calorietracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("1,961 kcal", o.items[0].second); assertEquals("Left" to "39 kcal", o.items[2]); assertEquals(listOf("Dinner", "670", "34%"), o.rows[2]) }
    @Test fun over() { assertEquals("Over", buildSpec().compute(buildSpec().defaults() + ("goal" to "1500")).items[2].first) }
    @Test fun twoParts() = assertEquals(650.0, parseFoods("Lunch, 650")[0].kcal, 0.0)
    @Test fun bad() { assertThrows(InputError::class.java) { parseFoods("Roti 2 120") } }
}
