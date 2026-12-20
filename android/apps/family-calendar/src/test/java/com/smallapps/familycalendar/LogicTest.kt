package com.smallapps.familycalendar

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }
    private fun d(s: String) = LocalDate.parse(s)

    @Test fun twoWeeks() {
        // 16-29 Dec: football 16 and 23 Dec, PTM and dentist 18 Dec, mehndi 20, Quran 21 and 28, Quaid Day 25, dinner 26 = 9 on 8 days.
        // The bill (1st of each month) and the birthday (14 Mar) fall outside. 16 Dec 2026 is a Wednesday.
        val o = run()
        assertEquals("Today, Wed 16 Dec" to "18:00-19:00 Football practice (Ahmed)", o.items[0])
        assertEquals("Nothing planned", o.items[1].second)
        assertEquals("Next 14 days" to "9 events on 8 days", o.items[2])
        assertEquals("Fri 18 Dec: Ammi has Parent-teacher meeting 09:00-10:00 and Dentist, Dr. Hina 09:30-11:00", o.items[3].second)
        // Ahmed: football twice, PTM, and the two family days = 5.
        assertEquals("Ahmed (5 events)", o.items[4].second)
        assertEquals(listOf("Wed", "Fri", "Fri", "Sun", "Mon", "Wed", "Fri", "Sat", "Mon"), o.rows.map { it[1] })
        assertEquals(listOf("2026-12-20", "Sun", "All day", "Everyone", "Cousin's mehndi, Faisalabad"), o.rows[3])
        assertEquals(listOf("2026-12-28", "Mon", "17:00", "Sara", "Quran class (weekly)"), o.rows[8])
        assertEquals(listOf("Family plan, Wed 16 Dec to Tue 29 Dec", "", "Wed 16 Dec", "  18:00-19:00 Ahmed: Football practice", "", "Fri 18 Dec",
            "  09:00-10:00 Ammi, Ahmed: Parent-teacher meeting"), o.text!!.lines().take(7))
    }

    @Test fun personAndLongerRange() {
        val s = run(mapOf("person" to "sara"))
        assertEquals(4, s.rows.size); assertEquals("None", s.items[3].second); assertEquals("Sara (4 events)", s.items[4].second)
        // 60 days (to 13 Feb 2027) brings in the bill on 1 Jan and 1 Feb.
        assertEquals(2, run(mapOf("days" to "60")).rows.count { it[4].startsWith("Pay electricity") })
    }

    @Test fun repeatsAndClashes() {
        val m = parseEvents("2027-01-31 | 10:00 | Abbu | Rent | monthly")[0]
        assertEquals(listOf(d("2027-02-28"), d("2027-03-31")), m.dates(d("2027-02-01"), d("2027-04-01")))
        assertEquals(listOf(d("2027-02-28")), parseEvents("2024-02-29 | all day | Ali | Birthday | yearly")[0].dates(d("2027-02-01"), d("2027-03-01")))
        assertEquals(listOf(d("2026-12-23"), d("2026-12-30")), parseEvents("2026-01-07 | 17:00 | Sara | Class | weekly")[0].dates(d("2026-12-17"), d("2026-12-31")))
        val all = run(mapOf("events" to "2026-12-20 | 10:00 | All | Lunch\n2026-12-20 | 10:30 | Sara | Tuition\n2026-12-20 | 11:00-12:00 | Ali | Match"))
        assertEquals("Sun 20 Dec: Sara has Lunch 10:00 and Tuition 10:30", all.items[3].second)
        val back = run(mapOf("events" to "2026-12-20 | 09:00-10:00 | Ali | A\n2026-12-20 | 10:00-11:00 | Ali | B"))
        assertEquals("None", back.items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseEvents("") }
        assertThrows(InputError::class.java) { parseEvents("2026-12-18 | 09:00 | Ammi") }
        assertThrows(InputError::class.java) { parseEvents("2026-12-18 | 25:00 | Ammi | X") }
        assertThrows(InputError::class.java) { parseEvents("2026-12-18 | 22:00-01:00 | Ammi | X") }
        assertThrows(InputError::class.java) { parseEvents("2026-12-18 | 9am | Ammi | X") }
        assertThrows(InputError::class.java) { parseEvents("2026-12-18 | 09:00 | Ammi | X | daily") }
        assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "400")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("person" to "Bilal")) }
        assertEquals("No event has \"Bilal\". Names in the calendar: Ahmed, Ammi, Sara, Abbu.", e.message)
    }
}
