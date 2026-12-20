package com.smallapps.bloodpressurediary

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Top (136+132+128+126+124)/5 = 129.2, bottom 411/5 = 82.2, pulse 365/5 = 73.
        val o = spec.compute(spec.defaults())
        assertEquals("129/82", o.items[0].second); assertEquals("High, stage 1", o.items[1].second); assertEquals("Going down", o.items[2].second); assertEquals("73", o.items[3].second)
    }
    @Test fun categories() {
        assertEquals("Normal", category(118, 76)); assertEquals("Elevated", category(124, 78)); assertEquals("High, stage 1", category(119, 80))
        assertEquals("High, stage 2", category(150, 85)); assertEquals("High, stage 2", category(180, 120)); assertEquals("Very high (seek care now)", category(185, 100))
    }
    @Test fun boundaries() {
        // ACC/AHA 2017: 120-129 with bottom under 80 is elevated; a bottom of exactly 80 is stage 1; 140 or 90 is stage 2.
        assertEquals("Elevated", category(129, 79)); assertEquals("High, stage 1", category(120, 80)); assertEquals("High, stage 1", category(139, 89))
        assertEquals("High, stage 2", category(140, 70)); assertEquals("High, stage 2", category(110, 90)); assertEquals("Very high (seek care now)", category(150, 121))
        assertEquals("Average of the last 5", spec.compute(spec.defaults()).items[0].first)
    }
    @Test fun lastTwo() {
        // (126+124)/2 = 125, (80+79)/2 = 79.5 rounds to 80.
        val o = spec.compute(spec.defaults() + ("last" to "2")); assertEquals("125/80", o.items[0].second)
        assertEquals("Need 4 readings", spec.compute(mapOf("log" to "2026-12-01 120/80", "last" to "7")).items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBp("2026-12-01 80/120") }
        assertThrows(InputError::class.java) { parseBp("2026-12-01 120/80 5") }
        assertThrows(InputError::class.java) { parseBp("2026-02-30 120/80") }
        assertThrows(InputError::class.java) { parseBp("") }
    }
}
