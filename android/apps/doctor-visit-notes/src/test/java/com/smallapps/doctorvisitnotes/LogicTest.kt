package com.smallapps.doctorvisitnotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Fees 1,500 + 3,000 + 3,000 + 3,500 + 1,500 = 12,500. Dr. Sana's follow-up of 5 Nov was kept (seen again 8 Nov);
        // Dr. Ayesha's 20 Dec is 4 days away; Dr. Bilal's 14 Dec was 2 days ago with no visit since.
        // Hydrocortisone 5 Oct + 30 days ends 3 Nov; Panadol 10-12 Dec; Augmentin 10-16 Dec (7 days) so today is its last day.
        val o = run()
        assertEquals("5 visits to 3 doctors", o.items[0].second)
        assertEquals("Rs 12,500 (Rs 12,500 in 2026)", o.items[1].second)
        assertEquals("Dr. Ayesha Khan on 2026-12-20 (in 4 days)", o.items[2].second)
        assertEquals("Dr. Bilal Ahmed, was due 2026-12-14 (2 days ago)", o.items[3].second)
        assertEquals("2: Amlodipine 5mg, Augmentin 625mg", o.items[4].second)
        assertEquals("2", o.items[5].second)
        assertEquals("Taking now:\nAmlodipine 5mg: 1 a day, morning, ongoing since 2026-11-20 (Dr. Ayesha Khan)\n" +
            "Augmentin 625mg: 3 a day, after food, last day today, 3 doses left (Dr. Bilal Ahmed)", o.text)
        assertEquals(listOf("2026-12-10", "Dr. Bilal Ahmed", "GP, Al-Shifa Clinic", "Rs 1,500", "Throat infection, rest 3 days (next 2026-12-14)", "Augmentin 625mg, Panadol 500mg"), o.rows[0])
        assertEquals("2026-09-12", o.rows[4][0])
    }

    @Test fun earlierDay() {
        // On 12 Dec: Augmentin 12-16 Dec is 5 days, 3 a day = 15 doses; Panadol ends today; Dr. Bilal's follow-up is in 2 days.
        val o = run(mapOf("today" to "2026-12-12"))
        assertEquals("Dr. Bilal Ahmed on 2026-12-14 (in 2 days)", o.items[2].second)
        assertEquals("None", o.items[3].second)
        assertEquals("Augmentin 625mg: 3 a day, after food, 5 days left (to 2026-12-16), 15 doses incl. today (Dr. Bilal Ahmed)", o.text!!.lines()[2])
        assertEquals("Panadol 500mg: 3 a day, only if fever, last day today, 3 doses left (Dr. Bilal Ahmed)", o.text!!.lines()[3])
    }

    @Test fun search() {
        val s = run(mapOf("search" to "SANA"))
        assertEquals("2 visits to 1 doctor", s.items[0].second); assertEquals("Rs 6,000 (Rs 6,000 in 2026)", s.items[1].second)
        assertEquals("None booked", s.items[2].second); assertEquals("1", s.items[5].second); assertNull(s.text)
        val a = run(mapOf("search" to "augmentin"))
        assertEquals("1 visit to 1 doctor", a.items[0].second); assertEquals("1: Augmentin 625mg", a.items[4].second)
        assertEquals("No visit matches \"x-ray\"", run(mapOf("search" to "x-ray")).items[0].second)
        assertEquals(LocalDate.parse("2026-12-16"), parseMedicines("2026-12-10 | A | 2x | 7 days")[0].end)
    }

    @Test fun feesAndDoseWordings() {
        // "rs 3,500" and "Rs. 1,00,000" are read as 3,500 and 100,000 rupees.
        assertEquals(3500.0, rupees("rs 3,500", "fee"), 0.0)
        assertEquals(100000.0, rupees("Rs. 1,00,000", "fee"), 0.0)
        // "2 times a day", "3 x per day", "1 a day" and "2x" all give the times a day.
        assertEquals(listOf(2, 3, 1, 2), parseMedicines("2026-12-10 | A | 2 times a day | 5 days\n2026-12-10 | B | 3 x per day | 5 days\n2026-12-10 | C | 1 a day | 5\n2026-12-10 | D | 2x | 5").map { it.perDay })
        // 10 Dec + 5 days: 10, 11, 12, 13, 14, so the last day is 14 Dec.
        assertEquals(LocalDate.parse("2026-12-14"), parseMedicines("2026-12-10 | C | 1 a day | 5")[0].end)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseVisits("", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-11-20 | Dr. A", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-20 | Dr. A | GP | 1000", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-11-20 | Dr. A | GP | 10,00", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-11-20 | Dr. A | GP | 1000 | ok | next 2026-11-19", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-11-20 | Dr. A | GP | free", today) }
        assertThrows(InputError::class.java) { parseMedicines("2026-12-10 | Augmentin | 0 | 7 days") }
        assertThrows(InputError::class.java) { parseMedicines("2026-12-10 | Augmentin | 2 | a week") }
        assertThrows(InputError::class.java) { parseMedicines("2026-12-10 | Augmentin | twice | 7 days") }
        assertThrows(InputError::class.java) { rupees("Rs 35,00", "fee") }
        val e = assertThrows(InputError::class.java) { run(mapOf("today" to "16-12-2026")) }
        assertEquals("Enter Today as YYYY-MM-DD.", e.message)
    }
}
