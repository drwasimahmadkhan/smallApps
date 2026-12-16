package com.smallapps.multiplicationtables

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    @Test fun seven() { val t = table(7, 10); assertEquals(listOf("7 × 10", "70"), t.last()); assertEquals(10, t.size) }
    @Test fun quizUnique() { val q = quiz(9, 12, 10, Random(4)); assertEquals(10, q.map { it.first }.toSet().size); assertTrue(q.all { it.second.toInt() % 9 == 0 }) }
    @Test fun fraction() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("n" to "2.5")) } }
}
