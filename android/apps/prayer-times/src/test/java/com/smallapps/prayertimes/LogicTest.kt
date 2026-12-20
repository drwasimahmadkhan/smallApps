package com.smallapps.prayertimes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + ("date" to "2026-12-16") + m)
    private val tol = 1.0 / 60 // one minute

    // Reference values below come from a separate implementation of the NOAA solar calculator (Meeus) formulas,
    // not from this code: Lahore 31.550 N, 74.343 E, UTC+5, 16 Dec 2026, Fajr/Isha 18 deg, Hanafi Asr:
    // Fajr 5.4676 h, Sunrise 6.9166, Dhuhr 11.9691, Asr 15.4002, Maghrib 17.0207, Isha 18.4697.
    @Test fun lahoreWinterMatchesNoaa() {
        val d = prayerTimes(31.550, 74.343, 5.0, LocalDate.of(2026, 12, 16), METHODS[0], 2)
        listOf(5.4676, 6.9166, 11.9691, 15.4002, 17.0207, 18.4697).forEachIndexed { i, ref -> assertEquals(NAMES[i], ref, d.t[i], tol) }
        val o = run()
        assertEquals("Fajr" to "5:28 am", o.items[0]); assertEquals("Sunrise" to "6:55 am", o.items[1])
        assertEquals("Asr" to "3:24 pm", o.items[3]); assertEquals("Maghrib" to "5:01 pm", o.items[4])
        assertEquals(listOf("2026-12-16", "5:28 am", "6:55 am", "11:58 am", "3:24 pm", "5:01 pm", "6:28 pm"), o.rows[0])
        assertEquals(7, o.rows.size)
    }

    // Karachi 24.860 N, 67.010 E on 21 June 2026, standard Asr, 18/18: NOAA reference 4.2348, 5.7206, 12.5624, 15.9198, 19.4042, 20.8900.
    @Test fun karachiSummerStandardAsr() {
        val d = prayerTimes(24.860, 67.010, 5.0, LocalDate.of(2026, 6, 21), METHODS[0], 1)
        listOf(4.2348, 5.7206, 12.5624, 15.9198, 19.4042, 20.8900).forEachIndexed { i, ref -> assertEquals(NAMES[i], ref, d.t[i], tol) }
        val o = run(mapOf("city" to "Karachi", "date" to "2026-06-21", "asr" to "Shafi'i, Maliki, Hanbali (shadow equal)", "h24" to "true"))
        assertEquals("Isha" to "20:53", o.items[5]); assertEquals("Fasting day (Fajr to Maghrib)" to "15 h 10 min", o.items[7 - 1])
    }

    // Equator at Greenwich on the March equinox: a 12-hour day centred on 12:07 (equation of time about -7.5 min).
    @Test fun equinoxAtEquator() {
        val d = prayerTimes(0.0, 0.0, 0.0, LocalDate.of(2026, 3, 20), METHODS[1], 1)
        assertEquals(12.1239, d.t[2], tol); assertEquals(6.0696, d.t[1], tol); assertEquals(18.1781, d.t[4], tol)
        // Isha (17 deg) about 65 min after sunset: near the equator the sun sinks almost straight down at 15 deg an hour.
        assertEquals(19.2557, d.t[5], tol)
    }

    @Test fun ummAlQuraIshaIsNinetyMinutesAfterMaghrib() {
        val d = prayerTimes(21.4225, 39.8262, 3.0, LocalDate.of(2026, 12, 16), METHODS[2], 1)
        assertEquals(90.0, (d.t[5] - d.t[4]) * 60, 1e-9)
    }

    @Test fun nextPrayer() {
        assertEquals("Next prayer" to "Asr at 3:24 pm, in 1 h 4 min", run(mapOf("now" to "14:20")).items[6])
        // After Isha the next is tomorrow's Fajr (17 Dec, about 5:29 am).
        val late = run(mapOf("now" to "11:00 pm")).items[6].second
        assertTrue(late, late.startsWith("Fajr tomorrow at 5:2"))
    }

    @Test fun highLatitudeUsesRule() {
        // Oslo-like 60 N in June: 18 deg twilight never ends, so Fajr and Isha are estimated; no NaN.
        val d = prayerTimes(60.0, 10.75, 2.0, LocalDate.of(2026, 6, 21), METHODS[0], 1)
        assertTrue(d.estimated); assertTrue(d.t.none { it.isNaN() })
        assertTrue(d.t[0] < d.t[1] && d.t[5] > d.t[4])
    }

    @Test fun clocks() {
        assertEquals("12:00 am", clock(0.0, false)); assertEquals("12:30 pm", clock(12.5, false)); assertEquals("23:59", clock(23.99, true))
        assertEquals(14 * 60 + 20, parseTime("2:20 PM", "t")); assertEquals(5, parseTime("12:05 am", "t"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "80, 10", "tz" to "1")) }
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "33.6, 73.0", "tz" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "40")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "25:00")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("date" to "2026-02-30")) }
        assertEquals("Date is not a real calendar date.", e.message)
    }
}
