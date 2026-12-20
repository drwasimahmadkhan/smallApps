package com.smallapps.postureremindermobile

import com.smallapps.common.InputError
import com.smallapps.common.Reminders
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalDateTime

class LogicTest {
    private val today = LocalDate.parse("2026-12-18") // a Friday; Mon 14 Dec starts the week
    private val spec = buildSpec(today)
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun defaultWorkDay() {
        // 09:00-17:00 every 45 minutes: 09:45, 10:30, 11:15, 12:00, 12:45, (13:30 is in the 13:00-14:00 quiet hour), 14:15, 15:00, 15:45, 16:30.
        val o = run()
        assertEquals("9, from 09:45 to 16:30", o.items[0].second)
        assertEquals("90 minutes (12:45 to 14:15)", o.items[1].second)
        assertEquals("Mon-Fri", o.items[2].second)
        // Log: Tue 3 min, Wed 2 + 3 min, Thu 5 min; nothing yet today.
        assertEquals("0 breaks, 0 min (goal 4)", o.items[3].second)
        assertEquals("4 breaks, 13 min, on 3 days", o.items[4].second)
        assertEquals("3 work days in a row with a stretch", o.items[5].second)
        assertEquals(listOf("2026-12-12", "Sat", "0", "0", "Day off"), o.rows[0])
        assertEquals(listOf("2026-12-16", "Wed", "2", "5", "Missed"), o.rows[4])
        assertEquals(listOf("2026-12-18", "Fri", "0", "0", "Not yet"), o.rows[6])
        assertTrue(o.text!!.startsWith("Today's nudges: 09:45, 10:30, 11:15, 12:00, 12:45, 14:15, 15:00, 15:45, 16:30"))
    }

    @Test fun ownLogAndStreak() {
        val log = "2026-12-14 10:30, 3\n2026-12-14 15:00, 2\n2026-12-15, 5\n2026-12-17 11:15, 2\n2026-12-18 09:50, 3\n2026-12-18 12:05, 2.5"
        val o = run(mapOf("log" to log, "goal" to "2"))
        assertEquals("2 breaks, 5.5 min (goal 2)", o.items[3].second)
        assertEquals("6 breaks, 17.5 min, on 4 days", o.items[4].second)
        // Fri and Thu have stretches, Wed 16 Dec has none: a streak of 2.
        assertEquals("2 work days in a row with a stretch", o.items[5].second)
        assertEquals(listOf("2026-12-14", "Mon", "2", "5", "Met"), o.rows[2])
        assertEquals(listOf("2026-12-15", "Tue", "1", "5", "Missed"), o.rows[3])
        assertEquals(listOf("2026-12-18", "Fri", "2", "5.5", "Met"), o.rows[6])
        // Days off do not break a streak: Fri 11 and Mon 14 Dec in a row, Thu 10 Dec empty.
        val byDay = mapOf(LocalDate.parse("2026-12-11") to 1, LocalDate.parse("2026-12-14") to 1)
        val workDays = Reminders.parseDays("Mon-Fri", "work days")
        assertEquals(2, streak(byDay, workDays, LocalDate.parse("2026-12-14")))
        assertEquals(0, streak(byDay, workDays, LocalDate.parse("2026-12-16")))
        assertEquals("Day off: 0 breaks, 0 min", run(mapOf("today" to "2026-12-19", "log" to "")).items[3].second)
    }

    @Test fun nightShiftAndPlan() {
        // 22:00 to 06:00 every 60, no quiet hours: 23:00 ... 05:00 = 7 nudges, every gap 60 minutes.
        val o = run(mapOf("start" to "10 pm", "end" to "06:00", "every" to "60", "quietFrom" to "", "quietTo" to ""))
        assertEquals("7, from 23:00 to 05:00", o.items[0].second)
        assertEquals("60 minutes (22:00 to 23:00)", o.items[1].second)
        val plan = posturePlans(spec.defaults())[0]
        assertEquals(setOf(DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, DayOfWeek.THURSDAY, DayOfWeek.FRIDAY), plan.days)
        assertEquals(TIPS, plan.messages)
        // Friday's last nudge is 16:30; the next is Monday 09:45.
        assertEquals(LocalDateTime.parse("2026-12-21T09:45"), Reminders.next(listOf(plan), LocalDateTime.parse("2026-12-18T16:31"))!!.second)
    }

    @Test fun refusesBadInput() {
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("every" to "10")) }.message!!.contains("at least 15"))
        assertThrows(InputError::class.java) { run(mapOf("days" to "Mon-Funday")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "9")) }
        assertThrows(InputError::class.java) { run(mapOf("quietTo" to "")) } // only one quiet time
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-19, 3")) } // after today
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18, 0")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18 10:00 3")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18, three")) }
        assertEquals("Enter a valid number for the minutes on stretch line 1.", e.message)
        // A quiet hour that covers the only nudge (09:45 between 09:00 and 10:00).
        assertThrows(InputError::class.java) { run(mapOf("start" to "09:00", "end" to "10:00", "quietFrom" to "09:00", "quietTo" to "10:00")) }
    }
}
