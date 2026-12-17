package com.smallapps.cgpacalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun weighted() {
        // (3.0 x 10 + 4.0 x 10) / 20 = 3.5; commas between GPA and hours work too.
        assertEquals(3.5, cgpa("3.0 10\n4.0 10").cgpa, 1e-9); assertEquals(20.0, cgpa("3.0, 10\n4.0,10").credits, 1e-9)
        // Unequal hours: (2.0 x 3 + 4.0 x 1) / 4 = 2.5, not the plain average 3.0.
        assertEquals(2.5, cgpa("2.0 3\n4.0 1").cgpa, 1e-9)
    }
    @Test fun needed() {
        assertEquals(4.0, neededGpa(Cgpa(3.0, 10.0), 10.0, 3.5), 1e-9)
        assertEquals(3.90, roundUp2(3.8944), 1e-9); assertEquals(3.5, roundUp2(3.5000000001), 1e-9)
    }
    @Test fun defaults() {
        // 3.2 x 18 + 3.5 x 17 + 3.8 x 18 = 57.6 + 59.5 + 68.4 = 185.5 over 53 hours = 3.50.
        // Best next: (185.5 + 4 x 18) / 71 = 3.627 -> 3.63. Need (3.6 x 71 - 185.5) / 18 = 70.1 / 18 = 3.894 -> at least 3.90.
        val o = spec.compute(spec.defaults())
        assertEquals("3.50", o.items[0].second); assertEquals("53", o.items[1].second); assertEquals("185.5", o.items[2].second)
        assertEquals("3.63", o.items[3].second); assertEquals("At least 3.90", o.items[4].second)
        // Running CGPA: after 2 semesters (57.6 + 59.5) / 35 = 3.346 -> 3.35.
        assertEquals(listOf("2", "3.50", "17", "3.35"), o.rows[1]); assertEquals("3.50", o.rows[2][3])
    }
    @Test fun impossibleOrReached() {
        // Target 4: (284 - 185.5) / 18 = 5.47 -> not possible. Target 3: 27.5 / 18 = 1.528 -> 1.53. Target 2.5: already above.
        assertEquals("Not possible in one semester (needs 5.48)", spec.compute(spec.defaults() + ("target" to "4")).items[4].second)
        assertEquals("At least 1.53", spec.compute(spec.defaults() + ("target" to "3")).items[4].second)
        assertEquals("Reached even with a 0 GPA", spec.compute(spec.defaults() + ("target" to "2.5")).items[4].second)
        assertEquals(3, spec.compute(spec.defaults() + ("target" to "")).items.size)
    }
    @Test fun errors() {
        assertThrows(InputError::class.java) { cgpa("4.5 18") }
        assertThrows(InputError::class.java) { cgpa("3.0") }
        assertThrows(InputError::class.java) { cgpa("3.0 0") }
        assertThrows(InputError::class.java) { cgpa("3,4 18") }
        assertThrows(InputError::class.java) { cgpa("abc 18") }
        assertThrows(InputError::class.java) { cgpa("") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "4.2")) }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "high")) }
        assertTrue(e.message!!.contains("target CGPA"))
    }
}
