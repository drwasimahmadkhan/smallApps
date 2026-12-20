package com.smallapps.multiplicationtables

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import kotlin.random.Random

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    /** "7 × 8 = ?" worked out by the test itself. */
    private fun solve(q: String) = q.substringAfter(". ").removeSuffix(" = ?").split(" × ").map { it.toLong() }.let { it[0] * it[1] }

    @Test fun seven() {
        val t = table(7, 10); assertEquals(listOf("7 × 10", "70"), t.last()); assertEquals(10, t.size); assertEquals(listOf("12 × 12", "144"), table(12, 12).last())
        assertEquals(listOf("7 × 3", "21"), run().rows[2])
    }
    @Test fun quizUnique() { val q = quiz(9, 12, 10, Random(4)); assertEquals(10, q.map { it.first }.toSet().size); assertTrue(q.all { it.second.toInt() % 9 == 0 }) }
    @Test fun mixed() {
        val q = mixedQuiz(7, 10, 10, Random(1)); assertEquals(10, q.map { it.first }.toSet().size)
        assertTrue(q.all { (s, a) -> val (x, y) = s.removeSuffix(" = ?").split(" × ").map { it.toInt() }; x in 2..7 && x * y == a.toInt() })
        assertEquals(10, run(mapOf("mode" to MIXED)).rows.size)
    }
    @Test fun negative() { assertEquals(listOf("-3 × 2", "-6"), table(-3, 2)[1]) }

    @Test fun quizIsCheckedAndStaysPut() {
        // The questions do not change while answers are typed; answers stay hidden until answered.
        val m = mapOf("mode" to "Quiz (5 questions)")
        val qs = run(m).text!!.lines()
        assertEquals(qs, run(m + ("answers" to "1")).text!!.lines())
        assertNotEquals(qs, run(m + ("quiz" to "2")).text!!.lines())
        assertEquals(listOf("?"), run(m).rows.map { it[3] }.distinct())
        // All right except the 2nd (one too many) and the 5th left out: 3 of 4 right.
        val ans = qs.mapIndexed { i, q -> when (i) { 1 -> "${solve(q) + 1}"; 4 -> ""; else -> "${solve(q)}" } }.joinToString(", ")
        val o = run(m + ("answers" to ans))
        assertEquals("3 of 4 right (1 not answered)", o.items[0].second)
        assertEquals(qs[1].substringAfter(". ").replace("= ?", "= ${solve(qs[1])}"), o.items[1].second)
        assertEquals("✗", o.rows[1][4]); assertEquals("?", o.rows[4][3]); assertEquals("${solve(qs[4])}", run(m + ("show" to "true")).rows[4][3])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("n" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("n" to "1", "mode" to MIXED)) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to "Quiz (5 questions)", "answers" to "1,2,3,4,5,6")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to "Quiz (5 questions)", "answers" to "seven")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to "Quiz (5 questions)", "quiz" to "0")) }
    }
}
