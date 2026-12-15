package com.smallapps.gpacalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    @Test fun weighted() = assertEquals(3.5, gpaFromLines("Maths, A, 3\nArt C 1").gpa, 1e-9)
    @Test fun numericPoints() = assertEquals(3.25, gpaFromLines("3.5 1\n3.0 1").gpa, 1e-9)
    @Test fun errors() {
        assertThrows(InputError::class.java) { gpaFromLines("Maths, Z, 3") }
        assertThrows(InputError::class.java) { gpaFromLines("") }
        assertThrows(InputError::class.java) { gpaFromLines("Maths A x") }
    }
    @Test fun spec() { val s = buildSpec(); assertEquals("3.63", s.compute(s.defaults()).items[0].second) }
}
