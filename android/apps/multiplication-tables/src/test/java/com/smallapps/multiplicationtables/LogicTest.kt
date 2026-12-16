package com.smallapps.multiplicationtables

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    @Test fun seven() { val t = table(7, 10); assertEquals(listOf("7 × 10", "70"), t.last()); assertEquals(10, t.size); assertEquals(listOf("12 × 12", "144"), table(12, 12).last()) }
    @Test fun quizUnique() { val q = quiz(9, 12, 10, Random(4)); assertEquals(10, q.map { it.first }.toSet().size); assertTrue(q.all { it.second.toInt() % 9 == 0 }) }
    @Test fun mixed() {
        val q = mixedQuiz(7, 10, 10, Random(1)); assertEquals(10, q.map { it.first }.toSet().size)
        assertTrue(q.all { (s, a) -> val (x, y) = s.removeSuffix(" = ?").split(" × ").map { it.toInt() }; x in 2..7 && x * y == a.toInt() })
        assertEquals(10, buildSpec(Random(3)).compute(mapOf("n" to "7", "upto" to "10", "mode" to "Mixed quiz (tables 2 to this one)")).rows.size)
    }
    @Test fun negative() { assertEquals(listOf("-3 × 2", "-6"), table(-3, 2)[1]) }
    @Test fun bad() {
        val s = buildSpec()
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("n" to "2.5")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + mapOf("n" to "1", "mode" to "Mixed quiz (tables 2 to this one)")) }
    }
}
