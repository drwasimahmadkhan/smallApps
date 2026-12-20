package com.smallapps.common

import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class SpecTest {
    // Rule tested here: dots are decimal; valid 3-digit grouping commas are thousands;
    // otherwise a single comma with no dot is a decimal comma ("1,5" -> 1.5).
    // A comma-decimal locale resolves "1,500" as 1.5.
    @Test fun parsesNumbersWithCommas() = assertEquals(1234.5, Num.parse("1,234.5", "x"), 0.0)

    @Test fun parsesGroupedAmounts() = withFormatLocale(Locale.US) {
        assertEquals(1500.0, Num.parse("1,500", "x"), 0.0)
        assertEquals(1234567.89, Num.parse("1,234,567.89", "x"), 0.0)
        assertEquals(-1500.0, Num.parse("-1,500", "x"), 0.0)
        assertEquals(12345.0, Num.parse("12,345", "x"), 0.0)
        assertEquals(1500.0, Num.optional("1,500"))
    }

    @Test fun commaDecimalLocaleTakesPrecedenceOverGrouping() = withFormatLocale(Locale.GERMANY) {
        assertEquals(1.5, Num.parse("1,500", "x"), 0.0)
        assertEquals(1.5, Num.optional("1,500"))
    }

    private fun withFormatLocale(locale: Locale, test: () -> Unit) {
        val original = Locale.getDefault(Locale.Category.FORMAT)
        try {
            Locale.setDefault(Locale.Category.FORMAT, locale)
            test()
        } finally {
            Locale.setDefault(Locale.Category.FORMAT, original)
        }
    }

    @Test fun parsesDecimalCommas() {
        assertEquals(1.5, Num.parse("1,5", "x"), 0.0)
        assertEquals(1.5, Num.parse("1,50", "x"), 0.0)
        assertEquals(12.34, Num.parse("12,34", "x"), 0.0)
        assertEquals(1.5, Num.optional("1,5"))
        assertEquals(null, Num.optional("  "))
        assertEquals(null, Num.optional(null))
    }

    @Test fun rejectsMalformedCommas() {
        assertThrows(InputError::class.java) { Num.parse("1,23,456", "x") }
        assertThrows(InputError::class.java) { Num.parse("1,50,000", "x") }
        assertThrows(InputError::class.java) { Num.parse(",5", "x") }
        assertThrows(InputError::class.java) { Num.parse("5,", "x") }
        assertThrows(InputError::class.java) { Num.parse("1,500.5,0", "x") }
        assertThrows(InputError::class.java) { Num.parse("1,50.5", "x") }
        assertThrows(InputError::class.java) { Num.parse("1.234,5", "x") }
        assertThrows(InputError::class.java) { Num.parse("0,500.5", "x") }
        assertThrows(InputError::class.java) { Num.optional("1,2,3") }
    }

    @Test fun rejectsBadNumbers() {
        assertThrows(InputError::class.java) { Num.parse("abc", "x") }
        assertThrows(InputError::class.java) { Num.parse("-1", "x", min = 0.0) }
        assertThrows(InputError::class.java) { Num.parseInt("1.5", "x") }
        assertThrows(InputError::class.java) { Num.parse("1,5", "x", max = 1.4) }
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
