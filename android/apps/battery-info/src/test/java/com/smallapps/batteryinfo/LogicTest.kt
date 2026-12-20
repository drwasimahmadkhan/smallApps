package com.smallapps.batteryinfo

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun drainFromDefaultLog() {
        // 100 -> 52% from 08:00 to 16:40: 48% in 8 h 40 min = 5.538% an hour.
        // To 20%: 32 / 5.538 = 5.778 h = 5 h 47 min; to empty: 52 / 5.538 = 9 h 23 min; full: 100 / 5.538 = 18 h 3 min.
        // Current: 5.538% of 5000 mAh = 277 mA.
        val o = run()
        assertEquals("5.5% an hour", o.items[0].second)
        assertEquals("5 h 47 min", o.items[1].second)
        assertEquals("9 h 23 min", o.items[2].second)
        assertEquals("277 mA", o.items[3].second)
        assertEquals("18 h 3 min", o.items[4].second)
        // Per stretch: 14% in 2.5 h = 5.6, 16% in 2.75 h = 5.8, 18% in 3 h 25 min = 5.3.
        assertEquals(listOf("10:30", "86%", "-14%", "-5.6% an hour"), o.rows[1])
        assertEquals("-5.8% an hour", o.rows[2][3]); assertEquals("-5.3% an hour", o.rows[3][3])
    }

    @Test fun chargingAndPastMidnight() {
        // 22:00 30% -> 23:30 75%: +45% in 1.5 h = 30% an hour charging. 23:30 -> 01:00 next day: -5% in 1.5 h = 3.3% an hour.
        val o = run(mapOf("log" to "22:00, 30\n23:30, 75\n01:00, 70"))
        assertEquals("3.3% an hour", o.items[0].second)
        assertEquals("15 h", o.items[1].second) // (70 - 20) / 3.333
        assertEquals("30 h", o.items[4].second)
        assertEquals("30.0% an hour", o.items[5].second)
        assertEquals("01:00 (next day)", o.rows[2][0])
        assertEquals("Already at or below it: charge now", run(mapOf("log" to "09:00, 40\n10:00, 15")).items[1].second)
        assertEquals("No drop between readings yet", run(mapOf("log" to "09:00, 40\n10:00, 60")).items[0].second)
    }

    @Test fun androidCodesAndHelpers() {
        assertEquals("Good", healthLabel(2)); assertEquals("Overheating", healthLabel(3)); assertEquals("Not reported", healthLabel(1))
        assertEquals("Charging", statusLabel(2)); assertEquals("Full", statusLabel(5))
        assertEquals("USB", pluggedLabel(2)); assertEquals("Not plugged in", pluggedLabel(0))
        assertEquals("Normal", temperatureNote(31.5)); assertTrue(temperatureNote(46.0).startsWith("Hot"))
        assertTrue(temperatureNote(-2.0).startsWith("Too cold"))
        assertEquals(87, percent(87, 100)); assertEquals(50, percent(128, 256)); assertNull(percent(-1, 100))
        assertEquals("08:00, 100\n13:05, 7", appendReading("08:00, 100\n", 13, 5, 7))
        assertEquals("45 min", duration(0.75)); assertEquals("2 h", duration(2.0))
    }

    @Test fun badInputIsRefused() {
        val one = assertThrows(InputError::class.java) { run(mapOf("log" to "08:00, 100")) }
        assertTrue(one.message!!.contains("at least two"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "08:00, 100\n25:00, 50")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "08:00, 100\n10:30, 120")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "08:00, 100\n10:30 86")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "8am, 100\n10:30, 86")) }
        assertThrows(InputError::class.java) { run(mapOf("capacity" to "0")) }
        val same = assertThrows(InputError::class.java) { run(mapOf("log" to "10:00, 80\n10:00, 79")) }
        assertTrue(same.message!!.contains("same time"))
    }
}
