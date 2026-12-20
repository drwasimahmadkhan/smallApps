package com.smallapps.kidspocketmoney

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    @Test fun defaults() {
        // 30% of 500 = 150 a week; (6,000 - 1,200) / 150 = 32 weeks = 224 days, about 7.4 months; 150 x 52 = 7,800 a year.
        val o = spec.compute(spec.defaults())
        assertEquals("150.00", o.items[0].second); assertEquals("350.00", o.items[1].second)
        assertEquals("Time to save for Cricket bat" to "32 weeks (about 7.4 months)", o.items[2]); assertEquals("4,800.00", o.items[3].second); assertEquals("7,800.00", o.items[4].second)
        // Table every (32 + 5) / 6 = 6 weeks: after 6 weeks 1,200 + 900 = 2,100; after 36 weeks capped at the 6,000 goal.
        assertEquals(listOf("6 weeks", "2,100.00"), o.rows[0]); assertEquals(listOf("36 weeks", "6,000.00"), o.rows[5])
    }
    @Test fun dailyAndMonthly() {
        // 50% of 100 = 50 a day; 4,800 / 50 = 96 days (about 3.2 months); 50 x 365 = 18,250.
        val d = run(mapOf("every" to "Every day", "amount" to "100", "save" to "50"))
        assertEquals("96 days (about 3.2 months)", d.items[2].second); assertEquals("18,250.00", d.items[4].second)
        // 1,000 a month, 30% saved = 300; 4,800 / 300 = 16 months (under two years, so no conversion).
        assertEquals("16 months", run(mapOf("every" to "Every month", "amount" to "1000")).items[2].second)
        // 100 a month, 30% = 30; 4,800 / 30 = 160 months = 4,870 days / 365.25 = 13.3 years.
        assertEquals("160 months (about 13.3 years)", run(mapOf("every" to "Every month", "amount" to "100")).items[2].second)
        // One period only: singular.
        assertEquals("1 week", run(mapOf("have" to "5900")).items[2].second)
    }
    @Test fun reachedOrStuck() {
        assertEquals("Already there", run(mapOf("have" to "7000")).items[2].second)
        assertEquals("0.00", run(mapOf("have" to "7000")).items[3].second)
        assertEquals("Save a little to get there", run(mapOf("save" to "0")).items[2].second)
        assertTrue(run(mapOf("save" to "0.0001", "goal" to "100000000")).items[2].second.startsWith("Over 10,000"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("save" to "120")) }
        assertThrows(InputError::class.java) { run(mapOf("amount" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("have" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "six thousand")) }
    }
}
