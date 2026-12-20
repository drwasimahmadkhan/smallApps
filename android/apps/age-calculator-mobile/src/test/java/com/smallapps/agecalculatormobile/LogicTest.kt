package com.smallapps.agecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    @Test fun exact() { val a = age(LocalDate.of(1990, 6, 15), LocalDate.of(2026, 12, 15)); assertEquals(36, a.period.years); assertEquals(6, a.period.months); assertEquals(LocalDate.of(2027, 6, 15), a.next); assertEquals(182L, a.untilNext) }
    @Test fun leapDay() { assertEquals(LocalDate.of(2027, 2, 28), age(LocalDate.of(2004, 2, 29), LocalDate.of(2026, 3, 10)).next) }
    @Test fun leapDayBirthdayAgrees() {
        // Born 29 Feb 2000; in 2001 the birthday is shown on 28 Feb, so age is 1 year 0 months 0 days, not 11m30d.
        val a = age(LocalDate.of(2000, 2, 29), LocalDate.of(2001, 2, 28))
        assertEquals(1, a.period.years); assertEquals(0, a.period.months); assertEquals(0, a.period.days); assertEquals(0L, a.untilNext)
        val o = buildSpec().compute(mapOf("dob" to "2000-02-29", "on" to "2001-02-28"))
        assertEquals("1 year, 0 months, 0 days", o.items[0].second); assertEquals("Today! Happy birthday", o.items[1].second)
    }
    @Test fun birthdayToday() { assertEquals(0L, age(LocalDate.of(2000, 12, 15), LocalDate.of(2026, 12, 15)).untilNext) }
    @Test fun screen() {
        // 15 Jun 1990 to 16 Dec 2026: 36 y 6 m 1 d; 13,333 days; 15 June 1990 was a Friday.
        val s = buildSpec(); val o = s.compute(mapOf("dob" to "1990-06-15", "on" to "2026-12-16"))
        assertEquals("36 years, 6 months, 1 day", o.items[0].second); assertEquals("13,333", o.items[2].second); assertEquals("1,904", o.items[3].second)
        assertEquals("438", o.items[4].second); assertEquals("Friday", o.items[5].second)
    }
    // Leap-day baby: 29 Feb 2000 to 16 Dec 2026 is 26 y 9 m 17 d, 9,787 days; 2027 has no 29 Feb, so the birthday is kept on
    // Sunday 28 Feb 2027, 74 days later (15 + 31 + 28), turning 27. 29 Feb 2000 was a Tuesday.
    @Test fun leapDayScreen() {
        val o = buildSpec().compute(mapOf("dob" to "2000-02-29", "on" to "2026-12-16"))
        assertEquals("26 years, 9 months, 17 days", o.items[0].second)
        assertEquals("Sunday, 28 February 2027 (in 74 days), turning 27", o.items[1].second)
        assertEquals("9,787", o.items[2].second); assertEquals("Tuesday", o.items[5].second)
        assertEquals("Today! Happy birthday", buildSpec().compute(mapOf("dob" to "2000-12-16", "on" to "2026-12-16")).items[1].second)
        assertEquals("Thursday, 16 December 2027 (in 1 day), turning 27", buildSpec().compute(mapOf("dob" to "2000-12-16", "on" to "2027-12-15")).items[1].second)
    }
    @Test fun future() {
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("dob" to "1850-01-01", "on" to "2026-12-16")) }
        val e = assertThrows(InputError::class.java) { buildSpec().compute(mapOf("dob" to "2026-02-30", "on" to "2026-12-16")) }
        assertEquals("Date of birth is not a real calendar date.", e.message)
        assertThrows(InputError::class.java) { age(LocalDate.of(2030, 1, 1), LocalDate.of(2026, 1, 1)) }
        assertThrows(InputError::class.java) { buildSpec().compute(mapOf("dob" to "15-06-1990", "on" to "2026-12-16")) }
    }
}
