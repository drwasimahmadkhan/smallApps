package com.smallapps.salarybook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals(listOf("Imran", "32,000", "−2,133", "+800", "−5,000", "25,667"), o.rows[0])
        assertEquals(listOf("Akbar", "37,000", "−1,233", "+1,850", "−10,000", "27,617"), o.rows[2])
        assertEquals("21,667", o.rows[3][5]); assertEquals("102,951", o.items[0].second); assertEquals("15,000", o.items[1].second)
    }
    @Test fun advanceBig() = assertEquals("Advance not fully covered", buildSpec().compute(buildSpec().defaults() + ("staff" to "Ali, 10000, 0, 12000")).items[3].first)
    @Test fun bad() { assertThrows(InputError::class.java) { parseStaff("Ali") } }
}
