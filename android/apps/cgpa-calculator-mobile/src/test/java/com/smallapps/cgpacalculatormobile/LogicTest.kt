package com.smallapps.cgpacalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun weighted() { assertEquals(3.5, cgpa("3.0 10\n4.0 10").cgpa, 1e-9); assertEquals(20.0, cgpa("3.0 10\n4.0 10").credits, 1e-9) }
    @Test fun needed() { assertEquals(4.0, neededGpa(Cgpa(3.0, 10.0), 10.0, 3.5), 1e-9) }
    @Test fun defaults() {
        // 3.2 x 18 + 3.5 x 17 + 3.8 x 18 = 185.5 over 53 hours = 3.50; best next: (185.5 + 72) / 71 = 3.63; need (3.6 x 71 - 185.5) / 18 = 3.89.
        val o = spec.compute(spec.defaults())
        assertEquals("3.50", o.items[0].second); assertEquals("53", o.items[1].second); assertEquals("3.63", o.items[2].second); assertEquals("3.89", o.items[3].second)
    }
    @Test fun impossibleTarget() {
        assertTrue(spec.compute(spec.defaults() + ("target" to "4")).items[3].second.startsWith("Not possible"))
        assertEquals("1.53", spec.compute(spec.defaults() + ("target" to "3")).items[3].second); assertEquals("Reached even with a 0 GPA", spec.compute(spec.defaults() + ("target" to "2.5")).items[3].second)
    }
    @Test fun errors() {
        assertThrows(InputError::class.java) { cgpa("4.5 18") }
        assertThrows(InputError::class.java) { cgpa("3.0") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "4.2")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "high")) }
    }
}
