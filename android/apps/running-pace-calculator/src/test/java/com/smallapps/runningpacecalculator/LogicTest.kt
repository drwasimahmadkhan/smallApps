package com.smallapps.runningpacecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun parse() { assertEquals(3723.0, parseTime("1:02:03", "t"), 0.0); assertEquals("1:02:03", hms(3723.0)); assertEquals("5:30", hms(330.0)) }
    @Test fun defaults() {
        // 10 km in 55:00 = 5:30/km = 330*1.609344 = 531 s = 8:51/mile, 10.91 km/h; Riegel 3300*(0.5)^1.06 = 1,583 s.
        val o = spec.compute(spec.defaults())
        assertEquals("5:30", o.items[0].second); assertEquals("8:51", o.items[1].second); assertEquals("10.91 km/h", o.items[4].second)
        assertEquals(listOf("5K", "26:23"), o.rows[0]); assertEquals(listOf("Marathon", "4:13:01"), o.rows[3])
    }
    @Test fun pace() { assertEquals("5:00", spec.compute(mapOf("find" to "Pace", "dist" to "10", "time" to "50:00", "pace" to "")).items[0].second) }
    @Test fun time() { assertEquals("1:45:29", spec.compute(mapOf("find" to "Time", "dist" to "21.0975", "time" to "", "pace" to "5:00")).items[2].second) }
    @Test fun dist() { assertEquals("10.00 km", spec.compute(mapOf("find" to "Distance", "dist" to "", "time" to "1:00:00", "pace" to "6:00")).items[3].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTime("5:75", "pace") }
        assertThrows(InputError::class.java) { parseTime("99999999999", "time") }
        assertThrows(InputError::class.java) { parseTime("0:00", "time") }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("dist" to "-5")) }
    }

    @Test fun handWorkedHalf() {
        // Half marathon 21.0975 km in 1:52:30 = 6,750 s: 6,750 / 21.0975 = 319.94 s = 5:20 a km; x 1.609344 = 514.89 s = 8:35 a mile;
        // 21.0975 / 1.875 h = 11.25 km/h. Riegel 10K: 6,750 x (10 / 21.0975)^1.06 = 6,750 x 0.45323 = 3,059.3 s = 50:59.
        val o = spec.compute(mapOf("find" to "Pace", "dist" to "21.0975", "time" to "1:52:30", "pace" to ""))
        assertEquals("5:20", o.items[0].second); assertEquals("8:35", o.items[1].second); assertEquals("11.25 km/h", o.items[4].second)
        assertEquals(listOf("10K", "50:59"), o.rows[1]); assertEquals(listOf("Half marathon", "1:52:30"), o.rows[2])
    }
    @Test fun friendlyMessages() {
        assertEquals("Enter time as h:mm:ss or mm:ss.", assertThrows(InputError::class.java) { parseTime("55 min", "time") }.message)
        assertEquals("Time must be more than zero.", assertThrows(InputError::class.java) { parseTime("0:00:00", "time") }.message)
        // 100 hours at 0:01 a km would be 360,000 km.
        assertThrows(InputError::class.java) { spec.compute(mapOf("find" to "Distance", "dist" to "", "time" to "100:00:00", "pace" to "0:01")) }
    }
}
