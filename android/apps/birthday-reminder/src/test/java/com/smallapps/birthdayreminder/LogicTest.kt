package com.smallapps.birthdayreminder

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    val d = spec.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Hina (1994-12-16) turns 32 today; Abbu 28 Dec is 12 days away; Zara (29 Feb 2020) has 28 Feb 2027: 15 + 31 + 28 = 74 days, turns 7.
        val o = spec.compute(d)
        assertEquals("Best friend Hina", o.items[0].second); assertEquals("None", o.items[1].second); assertEquals("Abbu, in 12 days", o.items[2].second)
        assertEquals(listOf("Best friend Hina", "Wednesday, 16 December 2026", "Today", "32"), o.rows[0])
        assertEquals(listOf("Zara", "Sunday, 28 February 2027", "In 74 days", "7"), o.rows[3]); assertEquals("—", o.rows[5][3])
    }
    @Test fun leap() { assertEquals(LocalDate.of(2028, 2, 29), next(parsePeople("Z, 02-29")[0], LocalDate.of(2028, 1, 1))) }
    @Test fun within() { assertEquals("Abbu", spec.compute(d + ("ahead" to "14")).items[1].second) }
    @Test fun sameYearFutureRejected() {
        // Later this month in the same year is still a future date of birth.
        assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Baby, 2026-12-20")) }
        assertEquals("Baby's birth date 2026-12-20 is after today.", assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Baby, 2026-12-20")) }.message)
        // Today itself is a valid date of birth.
        val o = spec.compute(d + ("list" to "Baby, 2026-12-16"))
        assertEquals("Baby", o.rows[0][0]); assertEquals("Today", o.rows[0][2]); assertEquals("0", o.rows[0][3])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePeople("Ali, 13-40") }
        assertThrows(InputError::class.java) { parsePeople("Ali 03-14") }
        assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Baby, 2030-01-01")) }
    }
}
