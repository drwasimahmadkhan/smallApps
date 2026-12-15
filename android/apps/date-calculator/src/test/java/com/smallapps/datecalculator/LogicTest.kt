package com.smallapps.datecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    @Test fun leapYear() = assertEquals(366L, span(LocalDate.of(2024, 1, 1), LocalDate.of(2025, 1, 1), false).days)
    @Test fun weekdays() = assertEquals(5L, span(LocalDate.of(2026, 12, 14), LocalDate.of(2026, 12, 21), false).weekdays)
    @Test fun swappedAndInclusive() = assertEquals(10L, span(LocalDate.of(2026, 2, 10), LocalDate.of(2026, 2, 1), true).days)
    @Test fun badDate() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("a" to "2026-02-30")) } }
}
