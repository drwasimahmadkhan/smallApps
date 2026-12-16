package com.smallapps.birthdayreminder

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("Best friend Hina", o.items[0].second); assertEquals("None", o.items[1].second); assertEquals("Abbu, in 12 days", o.items[2].second)
        assertEquals(listOf("Best friend Hina", "Wednesday, 16 December 2026", "Today", "32"), o.rows[0])
        assertEquals(listOf("Zara", "Sunday, 28 February 2027", "In 74 days", "7"), o.rows[3]); assertEquals("—", o.rows[5][3])
    }
    @Test fun leap() = assertEquals(java.time.LocalDate.of(2028, 2, 29), next(parsePeople("Z, 02-29")[0], java.time.LocalDate.of(2028, 1, 1)))
    @Test fun bad() { assertThrows(InputError::class.java) { parsePeople("Ali, 13-40") } }
}
