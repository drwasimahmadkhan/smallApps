package com.smallapps.ramadantimetable

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) =
        s.compute(s.defaults() + mapOf("city" to "Lahore", "year" to "1448", "later" to "0", "today" to "2026-12-16") + m)

    // Umm al-Qura: 1 Ramadan 1448 = 8 Feb 2027, a 29-day month, Eid 9 Mar 2027 (published Umm al-Qura table; 1447 began 18 Feb 2026).
    @Test fun startDates() {
        assertEquals(LocalDate.of(2027, 2, 8) to 29, ramadanStart(1448, 0))
        assertEquals(LocalDate.of(2026, 2, 18) to 30, ramadanStart(1447, 0))
        assertEquals(LocalDate.of(2027, 2, 9), ramadanStart(1448, 1).first)
        assertEquals(1448, nextRamadanYear(LocalDate.of(2026, 12, 16))) // 7 Rajab 1448
        assertEquals(1449, nextRamadanYear(LocalDate.of(2027, 3, 20))) // after Eid
    }

    // Times checked against a separate NOAA-formula calculation for Lahore (31.550 N, 74.343 E, UTC+5, Fajr 18 deg):
    // 8 Feb 2027 Fajr 5.4726 h (5:28), sunset 17.7184 h (5:43); 8 Mar 2027 Fajr 5.0233 h (5:01), sunset 18.0901 h (6:05).
    @Test fun lahoreTimetable() {
        val o = run()
        assertEquals("Monday, 8 February 2027", o.items[0].second)
        assertEquals("Tuesday, 9 March 2027 (29 fasts)", o.items[1].second)
        assertEquals("Ramadan starts in 54 days (first sehri on the morning of 2027-02-08)", o.items[2].second)
        assertEquals(listOf("1", "2027-02-08", "Mon", "5:28 am", "5:43 pm", "12 h 15 min", "Rehmat"), o.rows[0])
        assertEquals(listOf("29", "2027-03-08", "Mon", "5:01 am", "6:05 pm", "13 h 04 min", "Nijaat"), o.rows[28])
        assertEquals("30 (if no moon)", o.rows[29][0]); assertEquals("5:00 am", o.rows[29][3])
        assertEquals("13 h 04 min on 2027-03-08", o.items[4].second); assertEquals("12 h 15 min on 2027-02-08", o.items[5].second)
    }

    @Test fun pakistanOneDayLaterAndCaution() {
        // Starting a day later: fast 1 is 9 Feb (Fajr 5.4612 h = 5:28, sunset 17.7330 h = 5:44); 10 minutes' caution gives 5:18 am.
        val o = run(mapOf("later" to "1", "sehriCaution" to "10", "iftarCaution" to "2", "today" to "2027-02-09"))
        assertEquals(listOf("1", "2027-02-09", "Tue", "5:18 am", "5:46 pm", "12 h 28 min", "Rehmat"), o.rows[0])
        assertEquals("Fast 1: sehri ends 5:18 am, iftar 5:46 pm", o.items[2].second)
        assertTrue(run(mapOf("today" to "2027-03-20")).items[2].second.contains("is over"))
    }

    @Test fun ashraBoundaries() {
        assertEquals("Rehmat", ashra(10)); assertEquals("Maghfirat", ashra(11)); assertEquals("Maghfirat", ashra(20)); assertEquals("Nijaat", ashra(21))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("year" to "2027")) }
        assertThrows(InputError::class.java) { run(mapOf("later" to "5")) }
        assertThrows(InputError::class.java) { run(mapOf("sehriCaution" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "31.5")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("today" to "16-12-2026")) }
        assertEquals("Enter Today as YYYY-MM-DD.", e.message)
    }
}
