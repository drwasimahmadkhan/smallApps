package com.smallapps.timerpresets

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun finishTogether() {
        // Ready at 20:30: karahi 35m starts 19:55, dough 30m 20:00, rice 25m 20:05, raita 15m 20:15, chai 7m 20:23.
        val o = run()
        assertEquals("Start Chicken karahi at" to "7:55 PM", o.items[0])
        assertEquals("35m", o.items[1].second)
        assertEquals("5 of 7 presets", o.items[2].second)
        assertEquals(listOf("Chicken karahi", "Roti dough rest", "Rice", "Raita in the fridge", "Chai"), o.rows.map { it[1] })
        assertEquals(listOf("5", "Chai", "7m", "8:23 PM", "8:30 PM"), o.rows[4])
    }

    @Test fun startTogetherPastMidnight() {
        // 11:45 pm + 1h 5m = 12:50 am, + 1h 30m = 1:15 am, both the next day.
        val o = run(mapOf("use" to "6 7", "mode" to "Start together at", "time" to "11:45 pm"))
        assertEquals("1:15 AM (next day) (Hair mehndi last)", o.items[0].second)
        assertEquals(listOf("7", "Washing machine", "1h 5m", "11:45 PM", "12:50 AM (next day)"), o.rows[0])
        // Finishing at 00:10 with a 35 minute dish means starting 11:35 pm the day before.
        assertEquals("11:35 PM (day before)", run(mapOf("use" to "1", "time" to "00:10")).items[0].second)
    }

    @Test fun oneAfterAnother() {
        // 6:00:00 + 2m 30s = 6:02:30, + 90s = 6:04:00, + 1 minute = 6:05:00.
        val o = spec.compute(mapOf("presets" to "Boil, 2m 30s\nSimmer, 90s\nRest, 1", "use" to "", "mode" to "One after another from", "time" to "6:00"))
        assertEquals("All done at" to "6:05:00 AM", o.items[0])
        assertEquals("5m", o.items[1].second)
        assertEquals(listOf("2", "Simmer", "1m 30s", "6:02:30 AM", "6:04:00 AM"), o.rows[1])
        assertEquals(90L, parseDuration("1.5", "x")); assertEquals(4800L, parseDuration("1h 20 min", "x"))
        assertEquals(12 * 3600L, parseClock("12 pm")); assertEquals(0L, parseClock("12:00 am"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePresets("") }
        assertThrows(InputError::class.java) { parsePresets("Chai 7m") }
        val e = assertThrows(InputError::class.java) { parsePresets("Chai, 7 minutes or so") }
        assertTrue(e.message!!.contains("Chai"))
        assertThrows(InputError::class.java) { parseDuration("0m", "x") }
        assertThrows(InputError::class.java) { parseDuration("25h", "x") }
        assertThrows(InputError::class.java) { parseClock("25:00") }
        assertThrows(InputError::class.java) { parseClock("13:00 pm") }
        assertThrows(InputError::class.java) { run(mapOf("use" to "1, 9")) }
        assertThrows(InputError::class.java) { run(mapOf("use" to "1, 1")) }
    }
}
