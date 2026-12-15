package com.smallapps.agecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    @Test fun exact() { val a = age(LocalDate.of(1990, 6, 15), LocalDate.of(2026, 12, 15)); assertEquals(36, a.period.years); assertEquals(6, a.period.months); assertEquals(LocalDate.of(2027, 6, 15), a.next) }
    @Test fun leapDay() = assertEquals(LocalDate.of(2027, 2, 28), age(LocalDate.of(2004, 2, 29), LocalDate.of(2026, 3, 10)).next)
    @Test fun birthdayToday() = assertEquals(0L, age(LocalDate.of(2000, 12, 15), LocalDate.of(2026, 12, 15)).untilNext)
    @Test fun future() { assertThrows(InputError::class.java) { age(LocalDate.of(2030, 1, 1), LocalDate.of(2026, 1, 1)) } }
}
