package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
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

    private fun message(block: () -> Unit): String = assertThrows(InputError::class.java) { block() }.message!!

    @Test fun commasOnlyAsGrouping() {
        assertEquals(1234567.0, Num.parse("1,234,567", "x"), 0.0)
        assertEquals(12345678.0, Num.parse("1,23,45,678", "x"), 0.0)   // lakh grouping
        assertEquals(-1234567.25, Num.parse("-12,34,567.25", "x"), 0.0)
        assertEquals(123456, Num.parseInt("1,23,456", "x"))
        for (bad in listOf("1,5", "120,50", ",5", "1,2345", "123,45,678", "1,,234", "1,234,5")) {
            assertEquals(bad, "Commas in Price may only group thousands, like 1,234,567 or 1,23,45,678. Use a point for decimals, like 1.5.", message { Num.parse(bad, "Price") })
        }
        assertEquals("Commas in Count may only group thousands, like 1,234,567 or 1,23,45,678. Use a point for decimals, like 1.5.", message { Num.parseInt("1,5", "Count") })
    }

    @Test fun onlyPlainDecimals() {
        assertEquals(360.0, Num.parse("3.6e2", "x"), 0.0)   // exponents still read
        assertEquals(0.5, Num.parse("+.5", "x"), 0.0)
        assertEquals(7.0, Num.parse(" 7. ", "x"), 0.0)
        for (bad in listOf("0x10", "NaN", "Infinity", "-Infinity", "1.5f", "12d", "1e400", "1 000", "abc", "", "  ", "--1", ".")) {
            assertEquals(bad, "Enter a valid number for Weight.", message { Num.parse(bad, "Weight") })
        }
        assertEquals("Enter a valid number for Weight.", message { Num.parse(null, "Weight") })
    }

    @Test fun limitMessagesStartWithACapital() {
        assertEquals("The amount must be at least 1.", message { Num.parse("0", "the amount", min = 1.0) })
        assertEquals("a must be greater than 0.", message { Num.parse("0", "a", positive = true) })   // one-letter name kept
        assertEquals("pH must be at most 14.", message { Num.parse("15", "pH", max = 14.0) })
        assertEquals("The count must be a whole number.", message { Num.parseInt("1.5", "the count") })
    }

    @Test fun optionalNumbers() {
        assertNull(Num.optional(null))
        assertNull(Num.optional(""))
        assertNull(Num.optional("   "))
        assertEquals(2500.0, Num.optional("2,500")!!, 0.0)
        assertEquals("Enter a valid number for Bonus.", message { Num.optional("abc", "Bonus") })
        assertEquals("Enter a valid number for this field.", message { Num.optional("abc") })
        assertEquals("Commas in Bonus may only group thousands, like 1,234,567 or 1,23,45,678. Use a point for decimals, like 1.5.", message { Num.optional("1,5", "Bonus") })
    }

    @Test fun neverMinusZero() {
        assertEquals("0.00", Num.fmt(-0.0))
        assertEquals("0.00", Num.fmt(-0.001))
        assertEquals("0", Num.fmt(-0.4, 0))
        assertEquals("0.00", Num.fmt(0.0))
        assertEquals("-0.01", Num.fmt(-0.006))
        assertEquals("-1,234.50", Num.fmt(-1234.5))
        assertEquals("0", Num.fmtSmart(-0.0))
    }

    @Test fun tinyValuesAreNotShownAsZero() {
        assertEquals("0.00", Num.fmt(-0.004))              // was "-0.00"
        assertEquals("0.00", Num.fmt(0.004))               // fixed places by default (money, scores)
        assertEquals("-0.004", Num.fmt(-0.004, keepTiny = true))
        assertEquals("0.00123", Num.fmt(0.0012345, keepTiny = true))   // 3 significant figures
        assertEquals("0.0", Num.fmt(0.0, 1, keepTiny = true))
        assertEquals("0.0000001", Num.fmtSmart(1e-7))      // was "0"
        assertEquals("-0.0000001", Num.fmtSmart(-1e-7))    // was "0"
        assertEquals("0.004", Num.fmtSmart(0.004, 2))
        assertEquals("1.23 × 10⁻¹¹", Num.fmtSmart(1.2345e-11))
        assertEquals("0", Num.fmtSmart(0.1 + 0.2 - 0.3))  // floating-point noise, not a real value
        assertEquals("-2 × 10⁻¹²", Num.fmt(-2e-12, keepTiny = true))
        assertEquals("1,234.57", Num.fmtSmart(1234.5678, 2))
        assertEquals("3", Num.fmtSmart(2.9999999999))      // floating-point noise still rounds
    }

    @Test fun pctWithoutANumber() {
        assertEquals("—", Num.pct(Double.NaN))
        assertEquals("—", Num.pct(Double.POSITIVE_INFINITY))
        assertEquals("12.35%", Num.pct(12.345))
    }

    @Test fun dateYearRangeAndMessages() {
        assertEquals("Start must be between the years 1900 and 2200.", message { Dates.parse("0001-01-01", "Start") })
        assertEquals("Start must be between the years 1900 and 2200.", message { Dates.parse("1899-12-31", "Start") })
        assertEquals("Start must be between the years 1900 and 2200.", message { Dates.parse("2201-01-01", "Start") })
        assertEquals(1900, Dates.parse("1900-01-01", "Start").year)
        assertEquals(2200, Dates.parse("2200-12-31", "Start").year)
        assertEquals(1583, Dates.parse("1583-10-15", "Start", minYear = 1583).year)
        assertEquals("The date on line 3 is not a real calendar date.", message { Dates.parse("2023-02-29", "the date on line 3") })
        assertEquals("The trip start must be between the years 1900 and 2200.", message { Dates.parse("0026-05-01", "the trip start") })
        assertEquals("Enter the date on line 3 as YYYY-MM-DD.", message { Dates.parse("2026-5-1", "the date on line 3") })
    }

    @Test fun sentenceCase() {
        assertEquals("The date", sentence("the date"))
        assertEquals("Date of birth", sentence("Date of birth"))
        assertEquals("x", sentence("x"))
        assertEquals("pH", sentence("pH"))
        assertEquals("", sentence(""))
    }

    @Test fun restoresOnlyValidSelectValues() {
        val s = AppSpec("T", "t", listOf(
            Field("unit", "Unit", FieldType.SELECT, "kg", listOf("kg", "lb")),
            Field("n", "N", default = "1"),
        )) { Output() }
        assertEquals(mapOf("unit" to "lb", "n" to "5"), s.restore(mapOf("unit" to "lb", "n" to "5")))
        assertEquals(mapOf("unit" to "kg", "n" to "1"), s.restore(mapOf("unit" to "stone", "n" to null)))   // stale option
        assertEquals(mapOf("unit" to "kg", "n" to "1"), s.restore(emptyMap()))
    }
}
