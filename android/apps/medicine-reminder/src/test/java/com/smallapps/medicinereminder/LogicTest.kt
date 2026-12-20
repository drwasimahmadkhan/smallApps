package com.smallapps.medicinereminder

import com.smallapps.common.InputError
import com.smallapps.common.Reminders
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime

class LogicTest {
    private val today = LocalDate.parse("2026-12-18") // a Friday
    private val spec = buildSpec(today, LocalTime.parse("10:00"))
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)
    private fun at(s: String) = LocalDateTime.parse(s)

    @Test fun defaultsOnFridayMorning() {
        // Antibiotic 08:00 + 20:00 from 15 Dec for 7 days (to Mon 21 Dec); blood pressure tablet 09:00 since 8 Nov; vitamin D from 20 Dec.
        // At 10:00 today the 08:00 and 09:00 doses are not logged and the 20:00 one is to come.
        val o = run()
        assertEquals("Antibiotic, today 20:00", o.items[0].second)
        assertEquals("0 taken, 0 missed, 2 not logged, 1 to come (of 3)", o.items[1].second)
        assertEquals("Antibiotic 08:00, Blood pressure tablet 09:00", o.items[2].second)
        // Last 7 days (12-18 Dec) up to now: antibiotic 2+2+2+1 = 7 doses, tablet 7 doses = 14; taken 5 + 1 = 6 (43%), missed 1, 7 not logged.
        assertEquals("6 of 14 doses (43%), 1 missed, 7 not logged", o.items[3].second)
        assertEquals("None", o.items[4].second)
        assertEquals(listOf("08:00", "Antibiotic", "Not logged"), o.rows[0])
        assertEquals(listOf("09:00", "Blood pressure tablet", "Not logged"), o.rows[1])
        assertEquals(listOf("20:00", "Antibiotic", "To come"), o.rows[2])
        assertEquals("Antibiotic: day 4 of 7, last day Mon 21 Dec 2026\n" +
            "Blood pressure tablet: ongoing, day 41 (since Sun 8 Nov 2026)\n" +
            "Vitamin D (Sun): starts Sun 20 Dec 2026 (in 2 days)", o.text)
    }

    @Test fun matchingTheLog() {
        val meds = parseMedicines("Antibiotic, 08:00 20:00, 2026-12-15, 7\nPanadol, 500 mg, 2 pm, 2026-12-18, 3 days")
        assertEquals("Panadol, 500 mg", meds[1].name)
        assertEquals(LocalDate.parse("2026-12-20"), meds[1].last)
        val log = parseLog("2026-12-18 08:00, Antibiotic, missed\n2026-12-18 08:00, antibiotic, taken\n" +
            "2026-12-18 14:40, Panadol, 500 mg, taken\n2026-12-18 12:00, Antibiotic, taken\n2026-12-17 20:00, Brufen, taken", today)
        val m = matchLog(meds, log)
        // The later line wins at the exact time; 14:40 is 40 minutes after the 14:00 dose; 12:00 is 4 hours from both doses.
        assertEquals(true, m.status[Dose(0, at("2026-12-18T08:00"))])
        assertEquals(true, m.status[Dose(1, at("2026-12-18T14:00"))])
        assertEquals(listOf("line 4: no Antibiotic dose near 12:00 on 2026-12-18", "line 5: no medicine called \"Brufen\" in the list"), m.unmatched)
        // The live card's buttons: the earliest unlogged dose up to 30 minutes ahead, written back as a log line the log can read.
        val due = doseToLog(meds, log, at("2026-12-18T19:45"))!!
        assertEquals(Dose(0, at("2026-12-18T20:00")), due)
        assertEquals("2026-12-18 20:00, Antibiotic, taken", logLine(meds, due, true))
        assertNull(doseToLog(meds, log, at("2026-12-18T19:00")))
        val panadol = logLine(meds, Dose(1, at("2026-12-18T14:00")), false)
        assertEquals("2026-12-18 14:00, Panadol, 500 mg, missed", panadol)
        val back = parseLog(panadol, today)[0]
        assertEquals("Panadol, 500 mg", back.name)
        assertEquals(false, back.taken)
    }

    @Test fun endedCourseAndPlans() {
        val o = run(mapOf("meds" to "Cough syrup, 08:00, 2026-12-01, 5", "log" to ""))
        assertEquals("None: every course has ended", o.items[0].second)
        assertEquals("No doses today", o.items[1].second)
        assertEquals("No doses were due", o.items[3].second)
        assertEquals("Cough syrup: course ended Sat 5 Dec 2026 (5 days)", o.text)
        val plans = medicinePlans(spec.defaults())
        assertEquals(3, plans.size)
        assertEquals(listOf(480, 1200), plans[0].times)
        assertEquals(LocalDate.parse("2026-12-21"), plans[0].lastDay)
        assertNull(plans[1].lastDay)
        // After tonight's 20:00 antibiotic the next reminder is tomorrow's 08:00 antibiotic (before the 09:00 tablet).
        assertEquals(0 to at("2026-12-19T08:00"), Reminders.next(plans, at("2026-12-18T20:30")))
    }

    @Test fun weeklyMedicine() {
        // Once a week on Sunday at 9 pm for 8 weeks from Tue 1 Dec: 56 days, so the last day is 25 Jan 2027.
        val meds = parseMedicines("Vitamin D, 9 pm on Sun, 2026-12-01, 8 weeks")
        assertEquals(LocalDate.parse("2027-01-25"), meds[0].last)
        assertTrue(dosesOn(meds, today).isEmpty())
        assertEquals(listOf(Dose(0, at("2026-12-20T21:00"))), dosesOn(meds, LocalDate.parse("2026-12-20")))
        assertEquals(0 to at("2026-12-20T21:00"), Reminders.next(medicinePlans(meds), at("2026-12-18T10:00")))
        assertEquals("Vitamin D (Sun): day 18 of 56, last day Mon 25 Jan 2027", courseLine(meds[0], today))
        // A three-day course from Mon 14 Dec has no Sunday in it.
        val e = assertThrows(InputError::class.java) { parseMedicines("Vitamin D, 21:00 on Sun, 2026-12-14, 3") }
        assertTrue(e.message!!.contains("no Sun in it"))
    }

    @Test fun refusesBadInput() {
        val e = assertThrows(InputError::class.java) { parseMedicines("") }
        assertTrue(e.message!!.contains("Add at least one medicine"))
        assertThrows(InputError::class.java) { parseMedicines("Antibiotic, 08:00 20:00, 2026-12-15") }
        val t = assertThrows(InputError::class.java) { parseMedicines("Antibiotic, 08:00 25:00, 2026-12-15, 7") }
        assertTrue(t.message!!.contains("The times on line 1 is not a real time"))
        assertThrows(InputError::class.java) { parseMedicines("Antibiotic, 08:00, 2026-12-15, 0") }
        assertThrows(InputError::class.java) { parseMedicines("Antibiotic, 08:00, 2026-02-30, 7") }
        assertThrows(InputError::class.java) { parseMedicines("A, 08:00, 2026-12-15, 7\na, 09:00, 2026-12-15, 7") }
        assertThrows(InputError::class.java) { parseLog("2026-12-18 08:00, Antibiotic, maybe", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-19 08:00, Antibiotic, taken", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-18, Antibiotic, taken", today) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "7.75")) }
        // Five medicines at 12 times each would be 60 reminders a day: over the limit of 48.
        val many = (1..5).joinToString("\n") { "M$it, 00:00 02:00 04:00 06:00 08:00 10:00 12:00 14:00 16:00 18:00 20:00 22:00, 2026-12-01, ongoing" }
        val limit = assertThrows(InputError::class.java) { run(mapOf("meds" to many, "log" to "")) }
        assertTrue(limit.message!!.contains("60 reminders"))
    }
}
