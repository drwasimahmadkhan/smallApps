package com.smallapps.donationtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun year() {
        // 5,000 + 42,000 + 8,000 + 35,000 + 10,000 + 5,000 = 105,000 = 87.5% of 120,000 (shown 88%), 15,000 to go.
        // Zakat 42,000 / 105,000 = 40%; Hospital twice = 10,000.
        val o = spec.compute(spec.defaults() + ("year" to "2026"))
        assertEquals("105,000", o.items[0].second); assertEquals("6", o.items[1].second); assertEquals("42,000 (Zakat, 2026-03-28)", o.items[2].second)
        assertEquals("88% of 120,000", o.items[3].second); assertEquals("15,000", o.items[4].second)
        assertEquals(listOf("Zakat", "1", "42,000", "40%"), o.rows[0]); assertEquals(listOf("Hospital", "2", "10,000", "10%"), o.rows.first { it[0] == "Hospital" })
    }
    @Test fun otherYear() {
        val o = spec.compute(spec.defaults() + ("year" to "2025")); assertEquals("0", o.items[0].second); assertEquals("None", o.items[2].second); assertEquals(0, o.rows.size)
        assertTrue(o.note.startsWith("6 entries from other years not counted"))
    }
    @Test fun groupedAndGoal() {
        // "42,000" and "1,25,000" are read as grouped numbers: 167,000 in 2027, past a 150,000 goal.
        val o = spec.compute(mapOf("log" to "2027-01-05, Zakat, 1,25,000\n2027-02-01, School fees, 42,000\n2026-12-31, Masjid, 500", "goal" to "150,000", "year" to "2027"))
        assertEquals("167,000", o.items[0].second); assertEquals("Goal reached", o.items[4].second); assertTrue(o.note.startsWith("1 entry from other years"))
        assertEquals(3, spec.compute(spec.defaults() + mapOf("year" to "2026", "goal" to "")).items.size)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-01-01, 500")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-02-30, Zakat, 500")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "2026-01-01, Zakat, 5,00")) }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goal" to "lots")) }
        assertTrue(e.message!!.contains("yearly goal"))
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("year" to "26")) }
    }
}
