package com.smallapps.donationtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun year() { val o = buildSpec().compute(buildSpec().defaults() + ("year" to "2026")); assertEquals("105,000", o.items[0].second); assertEquals("88% of 120,000", o.items[2].second); assertEquals(listOf("Zakat", "42,000", "40%"), o.rows[0]); assertEquals("10,000", o.rows.first { it[0] == "Hospital" }[1]) }
    @Test fun otherYear() { assertEquals("0", buildSpec().compute(buildSpec().defaults() + ("year" to "2025")).items[0].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("log" to "2026-01-01, 500")) } }
}
