package com.smallapps.nightlight

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun warmWhiteDefaults() {
        // Helland fit at 2,700 K (t = 27): green = 99.4708 × ln 27 − 161.1196 = 166.72 -> 167;
        // blue = 138.5177 × ln 17 − 305.0448 = 87.41 -> 87. 167 = A7, 87 = 57 in hex.
        // 30 min from 22:00 -> 22:30. Battery 80% − 5% × 0.5 h = 77.5%; 80 / 5 = 16 h.
        val o = run()
        assertEquals("Warm white 2,700 K: RGB 255, 167, 87 (#FFA757) at 20% brightness", o.items[0].second)
        assertEquals("22:30, after 30 min", o.items[1].second)
        assertEquals("About 77.5%", o.items[2].second)
        assertEquals("About 16 h at 5% an hour", o.items[3].second)
        assertEquals("87 of 255 (daylight 6,500 K has 250)", o.items[4].second)
        assertEquals(listOf("Deep red", "255, 0, 0", "0"), o.rows[0])
        // 1,900 K (t = 19): green = 99.4708 × ln 19 − 161.1196 = 131.77 -> 132, blue 0 (t ≤ 19).
        assertEquals(listOf("Candle 1,900 K", "255, 132, 0", "0"), o.rows[1])
        // 6,500 K (t = 65): green = 99.4708 × ln 65 − 161.1196 = 254.11; blue = 138.5177 × ln 55 − 305.0448 = 250.04.
        assertEquals(listOf("Daylight 6,500 K", "255, 254, 250", "250"), o.rows[4])
    }

    @Test fun ownTemperatureAndMidnight() {
        // 2,200 K (t = 22): green = 99.4708 × ln 22 − 161.1196 = 146.35 -> 146 (92 hex); blue = 138.5177 × ln 12 − 305.0448 = 39.16 -> 39 (27 hex).
        val o = run(mapOf("colour" to "My own colour temperature below", "start" to "23:45"))
        assertEquals("2,200 K: RGB 255, 146, 39 (#FF9227) at 20% brightness", o.items[0].second)
        assertEquals("00:15 (next day), after 30 min", o.items[1].second)
        // Above 6,600 K red falls: 10,000 K (t = 100): red = 329.6987 × 40^−0.1332 = 201.7 -> 202.
        assertEquals(Rgb(202, 218, 255), kelvinRgb(10000.0))
    }

    @Test fun batteryRunsOut() {
        // 10% at 5% an hour lasts 2 h, less than the 3 h the light would stay on.
        val o = run(mapOf("battery" to "10", "minutes" to "180"))
        assertEquals("Runs out first, after about 2 h", o.items[2].second)
        assertEquals("About 2 h at 5% an hour", o.items[3].second)
        assertEquals("Deep red: RGB 255, 0, 0 (#FF0000) at 5% brightness",
            run(mapOf("colour" to "Deep red", "brightness" to "5")).items[0].second)
    }

    @Test fun screenValues() {
        assertEquals(0.01f, windowBrightness(0), 1e-6f)
        assertEquals(0.2f, windowBrightness(20), 1e-6f)
        assertEquals(1f, windowBrightness(150), 1e-6f)
        assertEquals(0xFFFFA757.toInt(), Rgb(255, 167, 87).argb())
        assertEquals("#FFA757", Rgb(255, 167, 87).hex())
    }

    @Test fun badInputIsRefused() {
        val own = mapOf("colour" to "My own colour temperature below")
        val e = assertThrows(InputError::class.java) { run(own + ("kelvin" to "500")) }
        assertTrue(e.message!!.contains("at least 1000"))
        assertThrows(InputError::class.java) { run(mapOf("brightness" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("minutes" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "25:00")) }
        assertThrows(InputError::class.java) { run(mapOf("drain" to "none")) }
    }
}
