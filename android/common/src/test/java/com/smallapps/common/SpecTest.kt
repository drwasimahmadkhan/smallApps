package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class SpecTest {
    @Test fun parsesNumbersWithCommas() = assertEquals(1234.5, Num.parse("1,234.5", "x"), 0.0)

    @Test fun rejectsBadNumbers() {
        assertThrows(InputError::class.java) { Num.parse("abc", "x") }
        assertThrows(InputError::class.java) { Num.parse("-1", "x", min = 0.0) }
        assertThrows(InputError::class.java) { Num.parseInt("1.5", "x") }
    }

    @Test fun formats() {
        assertEquals("1,234,567.89", Num.fmt(1234567.891))
        assertEquals("2.5", Num.fmtSmart(2.50))
        assertEquals("3", Num.fmtSmart(3.0))
        assertEquals("12.5%", Num.pct(12.5, 1))
    }

    @Test fun dates() {
        assertEquals(2024, Dates.parse("2024-02-29", "d").year)
        assertThrows(InputError::class.java) { Dates.parse("2023-02-29", "d") }
        assertThrows(InputError::class.java) { Dates.parse("29/02/2024", "d") }
    }

    @Test fun specChecksIds() {
        assertThrows(IllegalArgumentException::class.java) {
            AppSpec("t", "t", listOf(Field("a", "A"), Field("a", "B"))) { Output() }
        }
    }

    @Test fun savesOnlyChangedValues() {
        val s = AppSpec("T", "t", listOf(Field("a", "A", default = "1"), Field("today", "Today", FieldType.DATE, "2026-12-16"))) { Output() }
        assertEquals(mapOf("a" to "5", "today" to null), s.toSave(mapOf("a" to "5", "today" to "2026-12-16")))
        assertEquals(mapOf("a" to null, "today" to "2026-01-01"), s.toSave(mapOf("a" to "1", "today" to "2026-01-01")))
    }
}
