package com.smallapps.donationtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun year() {
        // 5,000 + 42,000 + 8,000 + 35,000 + 10,000 + 5,000 = 105,000 = 87.5% of 120,000; zakat 42,000 = 40%.
        val o = spec.compute(spec.defaults() + ("year" to "2026"))
        assertEquals("105,000", o.items[0].second); assertEquals("6", o.items[1].second); assertEquals("88% of 120,000", o.items[2].second); assertEquals("15,000", o.items[3].second)
        assertEquals(listOf("Zakat", "42,000", "40%"), o.rows[0]); assertEquals("10,000", o.rows.first { it[0] == "Hospital" }[1])
    }
    @Test fun otherYear() { val o = spec.compute(spec.defaults() + ("year" to "2025")); assertEquals("0", o.items[0].second); assertEquals(0, o.rows.size) }
    @Test fun goalReached() { assertEquals("Goal reached", spec.compute(spec.defaults() + mapOf("year" to "2026", "goal" to "100000")).items[3].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-01-01, 500")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goal" to "lots")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("year" to "26")) }
    }
}
