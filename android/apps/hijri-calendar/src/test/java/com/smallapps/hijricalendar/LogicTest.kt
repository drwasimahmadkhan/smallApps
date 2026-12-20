package com.smallapps.hijricalendar

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

/**
 * References (Saudi Umm al-Qura announcements): 1 Ramadan 1446 = 1 Mar 2025, Eid ul Fitr 1446 = 30 Mar 2025,
 * Eid ul Adha 1446 = 6 Jun 2025, 1 Muharram 1447 = 26 Jun 2025, 1 Ramadan 1447 = 18 Feb 2026.
 * Pakistan (Ruet-e-Hilal) was one day later in 2025: Ramadan 2 Mar, Eid ul Fitr 31 Mar, Eid ul Adha 7 Jun.
 */
class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + mapOf("date" to "2025-03-01", "months" to "4")

    @Test fun firstOfRamadan1446() {
        val o = s.compute(d)
        assertEquals("1 Ramadan 1446 AH", o.items[0].second)
        assertEquals("Saturday, 1 March 2025", o.items[1].second)
        // Eid on 30 March means Ramadan 1446 had 29 days.
        assertEquals("Ramadan 1446 has", o.items[2].first); assertEquals("29 days", o.items[2].second)
        assertEquals("Ramadan begins, Today (Saturday, 1 March 2025)", o.items[3].second)
        assertEquals("Ramadan day 1 of 29", o.items[4].second)
        assertEquals(listOf("Ramadan begins", "Laylat al-Qadr (27th night)", "Eid ul Fitr", "Day of Arafah", "Eid ul Adha", "Islamic New Year"), o.rows.map { it[0] })
        assertEquals(listOf("Eid ul Fitr", "1 Shawwal 1446", "Sunday, 30 March 2025", "in 29 days"), o.rows[2])
        assertEquals(listOf("Eid ul Adha", "10 Dhul Hijjah 1446", "Friday, 6 June 2025", "in 97 days"), o.rows[4])
        assertEquals(listOf("Islamic New Year", "1 Muharram 1447", "Thursday, 26 June 2025", "in 117 days"), o.rows[5])
    }

    @Test fun pakistanOneDayLater() {
        val o = s.compute(d + ("adjust" to "-1"))
        assertEquals("Tomorrow (Sunday, 2 March 2025)", o.items[4].second)
        val byName = o.rows.associate { it[0] to it[2] }
        assertEquals("Monday, 31 March 2025", byName["Eid ul Fitr"]); assertEquals("Saturday, 7 June 2025", byName["Eid ul Adha"])
        assertEquals(LocalDate.of(2025, 3, 31), toGregorian(1446, 10, 1, -1))
    }

    @Test fun countdownAndConvert() {
        // 1 Jan to 18 Feb 2026 = 30 + 18 = 48 days.
        val o = s.compute(d + mapOf("date" to "2026-01-01", "convert" to "10/12/1446"))
        assertEquals("in 48 days (Wednesday, 18 February 2026)", o.items[4].second)
        assertEquals("10 Dhul Hijjah 1446 AH" to "Friday, 6 June 2025", o.items[5])
        assertEquals("1 Muharram 1447 AH", toHijri(LocalDate.of(2025, 6, 26), 0).toString())
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { s.compute(d + ("date" to "2025-02-30")) }
        assertThrows(InputError::class.java) { s.compute(d + ("adjust" to "5")) }
        assertThrows(InputError::class.java) { s.compute(d + ("months" to "0")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("convert" to "1 Ramadan")) }
        assertEquals("Write the Hijri date as day-month-year, like 1-9-1448 for 1 Ramadan 1448.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("convert" to "31-1-1447")) }
        assertThrows(InputError::class.java) { s.compute(d + ("convert" to "1-13-1447")) }
        assertThrows(InputError::class.java) { s.compute(d + ("convert" to "1-1-1700")) }
        assertThrows(InputError::class.java) { s.compute(d + ("date" to "1850-01-01")) }
    }
}
