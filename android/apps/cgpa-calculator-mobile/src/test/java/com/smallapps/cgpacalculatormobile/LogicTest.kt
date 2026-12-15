package com.smallapps.cgpacalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    @Test fun weighted() = assertEquals(3.5, cgpa("3.0 10\n4.0 10").cgpa, 1e-9)
    @Test fun needed() = assertEquals(4.0, neededGpa(Cgpa(3.0, 10.0), 10.0, 3.5), 1e-9)
    @Test fun errors() {
        assertThrows(InputError::class.java) { cgpa("4.5 18") }
        assertThrows(InputError::class.java) { cgpa("3.0") }
    }
    @Test fun impossibleTarget() {
        val s = buildSpec()
        val out = s.compute(s.defaults() + ("target" to "4"))
        assertEquals(true, out.items[2].second.startsWith("Not possible"))
    }
}
