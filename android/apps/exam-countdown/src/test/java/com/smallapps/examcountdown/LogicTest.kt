package com.smallapps.examcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2027-02-20") + m) }
    @Test fun next() { val o = run(); assertEquals("Physics in 10 days", o.items[0].second); assertEquals("3.0", o.rows[0][3]); assertTrue(o.items[2].second.startsWith("Yes")) }
    @Test fun tooTight() { assertEquals("No: not enough time before Physics", run(mapOf("avail" to "2")).items[2].second) }
    @Test fun sorted() { val e = parseExams("B, 2027-05-01\nA, 2027-04-01, 3"); assertEquals("A", e[0].name); assertEquals(0.0, e[1].hours, 0.0) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseExams("Maths 2027-01-01") } }
}
