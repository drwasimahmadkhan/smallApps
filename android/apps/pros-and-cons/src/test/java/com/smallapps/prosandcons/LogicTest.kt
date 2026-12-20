package com.smallapps.prosandcons

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun parse() {
        assertEquals(listOf("Salary" to 4, "Fun" to 1), parseItems("Salary 4\nFun", 1)); assertEquals(-2, parseItems("Commute 2", -1)[0].second)
        assertEquals("Top 10 list" to 1, parseItems("Top 10 list", 1)[0])
        assertEquals("Commute" to -2, parseItems("Commute -2", -1)[0]); assertEquals("Salary" to 3, parseItems("Salary +3", 1)[0])
    }
    @Test fun verdict() {
        // Pros 4 + 3 + 1 = 8, cons 2 + 3 = 5: yes, but not twice as strong; 8 / 13 = 62%.
        val o = spec.compute(spec.defaults())
        assertEquals("Leaning yes", o.items[0].second); assertEquals("8", o.items[1].second); assertEquals("5", o.items[2].second); assertEquals("62%", o.items[3].second)
        assertEquals("Higher salary (4)", o.items[4].second); assertEquals("Leave good team (3)", o.items[5].second)
        assertEquals(listOf("Higher salary", "+4"), o.rows[0])
        assertTrue(o.note.startsWith("Decision: Take the new job?"))
    }
    @Test fun otherVerdicts() {
        assertEquals("Strong no", spec.compute(mapOf("q" to "", "pros" to "A 1", "cons" to "B 2")).items[0].second)
        assertEquals("Even. Sleep on it, or add what is missing.", spec.compute(mapOf("q" to "", "pros" to "A 3", "cons" to "B 3")).items[0].second)
        val only = spec.compute(mapOf("q" to "", "pros" to "A", "cons" to ""))
        assertEquals("Strong yes", only.items[0].second); assertEquals("None listed", only.items[5].second); assertEquals("100%", only.items[3].second)
        // 3 against 4: leaning no (4 is less than twice 3).
        assertEquals("Leaning no", spec.compute(mapOf("q" to "", "pros" to "A 3", "cons" to "B 2\nC 2")).items[0].second)
    }
    @Test fun badWeight() {
        assertThrows(InputError::class.java) { parseItems("Thing 9", 1) }
        assertThrows(InputError::class.java) { parseItems("Thing 0", 1) }
        assertThrows(InputError::class.java) { parseItems("Thing 99999999999999", 1) } // was a crash (number too big for Int)
        val e = assertThrows(InputError::class.java) { parseItems("Long hours -3", 1) }
        assertTrue(e.message!!.contains("cons"))
        assertThrows(InputError::class.java) { spec.compute(mapOf("q" to "", "pros" to "", "cons" to "")) }
    }
}
