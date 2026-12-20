package com.smallapps.pillcounttracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private val base = mapOf("left" to "45", "date" to "2026-12-01", "times" to "2", "per" to "1", "lead" to "5", "supply" to "30", "today" to "2026-12-01")
    @Test fun sameDay() {
        // 45 tablets at 2 a day = 22 full days: 1 to 22 December; refill 5 days before running out on 23 December = 18 December; 60 - 45 = 15 more for 30 days.
        val o = spec.compute(base)
        assertEquals("45", o.items[0].second); assertEquals("22", o.items[1].second); assertEquals("Tuesday, 22 December 2026", o.items[2].second); assertEquals("Friday, 18 December 2026", o.items[3].second)
        assertEquals("Tablets to buy for 30 days' supply" to "15", o.items[4]); assertEquals("2", o.items[5].second)
    }
    @Test fun laterDay() {
        // 10 days later 20 tablets are used: 25 left, 12 full days.
        val o = spec.compute(base + ("today" to "2026-12-11")); assertEquals("25", o.items[0].second); assertEquals("12", o.items[1].second)
        // A 90-day supply needs 180 - 25 = 155 more.
        assertEquals("155", spec.compute(base + mapOf("today" to "2026-12-11", "supply" to "90")).items[4].second)
    }
    @Test fun halfTablets() {
        // Half a tablet 3 times a day = 1.5 a day: 10 tablets last 6 full days; 45 - 10 = 35 more for 30 days.
        val o = spec.compute(base + mapOf("left" to "10", "times" to "3", "per" to "0.5")); assertEquals("6", o.items[1].second); assertEquals("35", o.items[4].second)
        // 0.6 tablets at 0.2 a day is exactly 3 days, despite floating-point rounding.
        assertEquals("3", spec.compute(base + mapOf("left" to "0.6", "times" to "1", "per" to "0.2")).items[1].second)
    }
    @Test fun out() {
        val o = spec.compute(base + ("today" to "2027-01-30")); assertEquals("Already out", o.items[2].second); assertEquals("Now", o.items[3].second); assertEquals("0", o.items[0].second)
        assertEquals("Not enough for a full day", spec.compute(base + ("left" to "1")).items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(base + ("today" to "2026-11-30")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("left" to "1e12")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("times" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(base + ("supply" to "0")) }
        assertTrue(assertThrows(InputError::class.java) { spec.compute(base + ("date" to "1 Dec")) }.message!!.contains("YYYY-MM-DD"))
    }
}
