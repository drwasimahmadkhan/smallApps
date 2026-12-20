package com.smallapps.gpacalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun weighted() { assertEquals(3.5, gpaFromLines("Maths, A, 3\nArt C 1").gpa, 1e-9); assertEquals(4.0, gpaFromLines("Maths, A, 3\nArt C 1").credits, 1e-9) }
    @Test fun numericPoints() {
        assertEquals(3.25, gpaFromLines("3.5 1\n3.0 1").gpa, 1e-9)
        // (3.67 x 3 + 2.0 x 1) / 4 = 13.01 / 4 = 3.2525; course names may hold spaces and numbers.
        val g = gpaFromLines("Physics 2, A-, 3\nLab C 1"); assertEquals(3.2525, g.gpa, 1e-9); assertEquals("Physics 2", g.courses[0].name)
    }
    @Test fun spec() {
        // (3 x 4.0 + 4 x 3.33 + 2 x 3.67) / 9 = 32.66 / 9 = 3.63.
        val o = spec.compute(spec.defaults())
        assertEquals("3.63", o.items[0].second); assertEquals("9", o.items[1].second); assertEquals("32.66", o.items[2].second); assertEquals(listOf("Physics", "B+", "4", "13.32"), o.rows[1])
    }
    @Test fun newCgpa() {
        // (3.2 x 60 + 32.66) / 69 = 224.66 / 69 = 3.26.
        val o = spec.compute(spec.defaults() + mapOf("prevCgpa" to "3.2", "prevCredits" to "60"))
        assertEquals("3.26", o.items[3].second); assertEquals("Total credit hours" to "69", o.items[4])
    }
    @Test fun errors() {
        assertThrows(InputError::class.java) { gpaFromLines("Maths, Z, 3") }
        assertThrows(InputError::class.java) { gpaFromLines("") }
        assertThrows(InputError::class.java) { gpaFromLines("Maths A x") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("prevCgpa" to "3.2", "prevCredits" to "")) }
        // "NaN" used to slip through as credit hours and give a GPA of NaN.
        assertThrows(InputError::class.java) { gpaFromLines("Maths, A, NaN") }
        assertThrows(InputError::class.java) { gpaFromLines("Maths, 4.5, 3") }
        assertThrows(InputError::class.java) { gpaFromLines("Maths, A, 0") }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("prevCgpa" to "", "prevCredits" to "60")) }
        assertEquals("Enter your CGPA before this semester too, or clear the earlier credit hours.", e.message)
    }
}
