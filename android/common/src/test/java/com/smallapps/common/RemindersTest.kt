package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalDateTime

class RemindersTest {
    private fun at(s: String) = LocalDateTime.parse(s)
    private fun d(s: String) = LocalDate.parse(s)

    // 2026-12-18 is a Friday (1 Dec 2026 is a Tuesday, checked on a calendar), so 19-20 Dec are the weekend and 21 Dec is a Monday.
    private val posture = Reminders.every("Posture", listOf("Sit back", "Feet flat", "Stand up"), 45, 540, 1020,
        days = Reminders.parseDays("Mon-Fri", "work days"), quietFrom = 780, quietTo = 840)

    @Test fun readsTimes() {
        assertEquals(450, Reminders.parseTime("07:30", "wake time"))
        assertEquals(425, Reminders.parseTime("7.05", "wake time"))
        assertEquals(1170, Reminders.parseTime("7:30 pm", "t"))
        assertEquals(1170, Reminders.parseTime("7:30PM", "t"))
        assertEquals(0, Reminders.parseTime("12 am", "t"))
        assertEquals(735, Reminders.parseTime("12:15 p.m.", "t"))
        assertEquals(1439, Reminders.parseTime("23:59", "t"))
        assertEquals(listOf(480, 840, 1200), Reminders.parseTimes("20:00, 8 am  2 pm 08:00", "times"))
        assertEquals("07:05", Reminders.fmtTime(425))
        assertEquals("00:30", Reminders.fmtTime(1470))
        for (bad in listOf("24:00", "25:00", "7:60", "13 pm", "0 am", "seven", "", "730")) {
            assertThrows(bad, InputError::class.java) { Reminders.parseTime(bad, "the wake time") }
        }
        val e = assertThrows(InputError::class.java) { Reminders.parseTime("25:10", "the wake time") }
        assertEquals("The wake time is not a real time. Use hours 0 to 23 and minutes 0 to 59, like 19:05.", e.message)
    }

    @Test fun readsDays() {
        assertEquals(setOf(DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, DayOfWeek.THURSDAY, DayOfWeek.FRIDAY), Reminders.parseDays("Mon-Fri", "d"))
        assertEquals(setOf(DayOfWeek.FRIDAY, DayOfWeek.SATURDAY, DayOfWeek.SUNDAY, DayOfWeek.MONDAY), Reminders.parseDays("Fri - Mon", "d"))
        assertEquals(3, Reminders.parseDays("monday to Wednesday", "d").size)
        assertEquals(7, Reminders.parseDays("every day", "d").size)
        assertEquals(7, Reminders.parseDays("", "d").size)
        assertEquals(setOf(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY), Reminders.parseDays("Sat, Sun", "d"))
        assertEquals("Mon-Fri", Reminders.describeDays(Reminders.parseDays("Mon-Fri", "d")))
        assertEquals("Mon, Wed, Fri", Reminders.describeDays(Reminders.parseDays("fri wed mon", "d")))
        assertEquals("Sat, Sun", Reminders.describeDays(Reminders.parseDays("Sat-Sun", "d")))
        assertEquals("every day", Reminders.describeDays(Reminders.ALL_DAYS))
        val e = assertThrows(InputError::class.java) { Reminders.parseDays("Mon, Funday", "work days") }
        assertTrue(e.message!!.contains("\"funday\" is not a day"))
        assertThrows(InputError::class.java) { Reminders.parseDays("Mon-", "work days") }
        assertThrows(InputError::class.java) { Reminders.parseDays("Mo", "work days") }
    }

    @Test fun windowSlots() {
        // Water from 07:00 to 23:00 every 60 minutes: 08:00 ... 22:00, 15 reminders (none at bedtime itself).
        val water = Reminders.every("Water", listOf("Drink"), 60, 420, 1380)
        val w = Reminders.slotsOn(water, d("2026-12-18"))
        assertEquals(15, w.size)
        assertEquals(at("2026-12-18T08:00"), w.first())
        assertEquals(at("2026-12-18T22:00"), w.last())
        // Posture 09:00-17:00 every 45 with lunch 13:00-14:00 quiet: 9:45, 10:30, 11:15, 12:00, 12:45, (13:30 quiet), 14:15, 15:00, 15:45, 16:30.
        assertEquals(listOf(585, 630, 675, 720, 765, 855, 900, 945, 990), Reminders.minutesOfDay(posture))
        assertEquals(9, Reminders.slotsOn(posture, d("2026-12-18")).size)
        assertEquals(0, Reminders.slotsOn(posture, d("2026-12-19")).size) // Saturday
        // A night shift from 22:00 to 06:00 every 120 minutes: 00:00, 02:00, 04:00 of the next morning.
        val night = Reminders.every("Night", listOf("Move"), 120, 1320, 360)
        assertEquals(listOf(at("2026-12-19T00:00"), at("2026-12-19T02:00"), at("2026-12-19T04:00")), Reminders.slotsOn(night, d("2026-12-18")))
        assertEquals(9, Reminders.busiestDay(listOf(posture)))
        assertEquals(15 + 9, Reminders.busiestDay(listOf(water, posture)))
    }

    @Test fun nextAcrossWeekendsAndCourses() {
        assertEquals(at("2026-12-18T10:30"), Reminders.next(listOf(posture), at("2026-12-18T09:45"))!!.second)
        // After Friday's last nudge the next one is Monday 09:45.
        assertEquals(at("2026-12-21T09:45"), Reminders.next(listOf(posture), at("2026-12-18T16:30"))!!.second)
        val course = Reminders.daily("Antibiotic", listOf("Take it"), listOf(480, 1200), firstDay = d("2026-12-15"), lastDay = d("2026-12-21"))
        assertEquals(at("2026-12-15T08:00"), Reminders.next(listOf(course), at("2026-12-10T12:00"))!!.second)
        assertEquals(at("2026-12-21T20:00"), Reminders.next(listOf(course), at("2026-12-21T19:59"))!!.second)
        assertNull(Reminders.next(listOf(course), at("2026-12-21T20:00")))
        // Two plans: the earlier reminder wins and names its plan.
        val both = Reminders.next(listOf(posture, course), at("2026-12-18T07:00"))!!
        assertEquals(1, both.first)
        assertEquals(at("2026-12-18T08:00"), both.second)
        val up = Reminders.upcoming(listOf(posture, course), at("2026-12-18T16:00"), 3)
        assertEquals(listOf(at("2026-12-18T16:30"), at("2026-12-18T20:00"), at("2026-12-19T08:00")), up.map { it.second })
    }

    @Test fun dueSkipsStaleReminders() {
        val plans = listOf(posture)
        assertEquals(listOf(0 to at("2026-12-18T10:30")), Reminders.due(plans, at("2026-12-18T09:00"), at("2026-12-18T10:40")))
        assertEquals(emptyList<Pair<Int, LocalDateTime>>(), Reminders.due(plans, at("2026-12-18T10:30"), at("2026-12-18T10:40")))
        // Phone off from 09:00 to 12:30: only the 12:00 nudge is recent enough (within 60 minutes).
        assertEquals(listOf(0 to at("2026-12-18T12:00")), Reminders.due(plans, at("2026-12-18T09:00"), at("2026-12-18T12:30")))
        // 13:30 is in the quiet hour, so at 13:40 the last one was 12:45 (55 minutes ago); at 13:46 it is too old.
        assertEquals(listOf(0 to at("2026-12-18T12:45")), Reminders.due(plans, at("2026-12-18T12:00"), at("2026-12-18T13:40")))
        assertTrue(Reminders.due(plans, at("2026-12-18T12:00"), at("2026-12-18T13:46")).isEmpty())
        // Overnight (phone off since Thursday evening) still gives only the latest one.
        assertEquals(listOf(0 to at("2026-12-18T10:30")), Reminders.due(plans, at("2026-12-17T17:00"), at("2026-12-18T11:00")))
        // A clock moved back: nothing.
        assertTrue(Reminders.due(plans, at("2026-12-18T12:00"), at("2026-12-18T11:00")).isEmpty())
    }

    @Test fun alarmApproach() {
        val min = 60_000L
        assertEquals(10 * min, Reminders.alarmAt(0, 10 * min))
        assertEquals(20 * min, Reminders.alarmAt(0, 20 * min))
        // 100 minutes away: wake at 50; even 75% late (87.5) is still before the reminder.
        assertEquals(50 * min, Reminders.alarmAt(0, 100 * min))
        assertEquals(1000L, Reminders.alarmAt(1000L, 995L))
    }

    @Test fun rotatesMessages() {
        val a = Reminders.messageFor(posture, at("2026-12-18T09:45"))
        val b = Reminders.messageFor(posture, at("2026-12-18T10:30"))
        val c = Reminders.messageFor(posture, at("2026-12-18T11:15"))
        assertEquals(setOf("Sit back", "Feet flat", "Stand up"), setOf(a, b, c))
        assertEquals(a, Reminders.messageFor(posture, at("2026-12-18T12:00")))
    }

    @Test fun storesPlans() {
        val course = Reminders.daily("Eye drops | left", listOf("Two drops\nnow"), listOf(480, 1200), firstDay = d("2026-12-15"), lastDay = d("2026-12-21"))
        val back = Reminders.decode(Reminders.encode(listOf(posture, course)))
        assertEquals(posture, back[0])
        assertEquals("Eye drops | left", back[1].title)
        assertEquals(listOf("Two drops now"), back[1].messages)
        assertEquals(d("2026-12-21"), back[1].lastDay)
        assertTrue(Reminders.decode("").isEmpty())
        assertTrue(Reminders.decode("not a plan").isEmpty())
        assertTrue(Reminders.decode(Reminders.encode(listOf(posture)).replace("45", "5")).isEmpty())
    }

    @Test fun refusesBadPlans() {
        assertThrows(InputError::class.java) { Reminders.every("x", listOf("m"), 10, 540, 1020) }
        assertThrows(InputError::class.java) { Reminders.every("x", listOf("m"), 45, 540, 540) }
        val short = assertThrows(InputError::class.java) { Reminders.every("x", listOf("m"), 45, 540, 570) }
        assertTrue(short.message!!.contains("shorter than one gap of 45 minutes"))
        assertThrows(InputError::class.java) { Reminders.every("x", listOf("m"), 60, 540, 720, quietFrom = 500, quietTo = 800) }
        assertThrows(InputError::class.java) { Reminders.every("x", listOf("m"), 60, 540, 720, quietFrom = 600, quietTo = null) }
        assertThrows(InputError::class.java) { Reminders.daily("x", listOf("m"), emptyList()) }
        assertThrows(InputError::class.java) { Reminders.daily("x", listOf("m"), listOf(480), firstDay = d("2026-12-20"), lastDay = d("2026-12-19")) }
        // Every 15 minutes from 06:00 to 23:00 is 67 reminders a day: over the limit of 48. Every 30 is 33.
        val e = assertThrows(InputError::class.java) { Reminders.checkDailyLimit(listOf(Reminders.every("x", listOf("m"), 15, 360, 1380))) }
        assertTrue(e.message!!.contains("67 reminders"))
        Reminders.checkDailyLimit(listOf(Reminders.every("x", listOf("m"), 30, 360, 1380)))
        assertEquals(33, Reminders.busiestDay(listOf(Reminders.every("x", listOf("m"), 30, 360, 1380))))
    }

    @Test fun describesWhen() {
        val now = at("2026-12-18T10:00")
        assertEquals("today 12:00", Reminders.describeWhen(at("2026-12-18T12:00"), now))
        assertEquals("tomorrow 08:00", Reminders.describeWhen(at("2026-12-19T08:00"), now))
        assertEquals("Mon 09:45", Reminders.describeWhen(at("2026-12-21T09:45"), now))
        assertEquals("Tue 5 Jan 08:00", Reminders.describeWhen(at("2027-01-05T08:00"), now))
    }

    @Test fun dailyCap() {
        assertTrue(Reminders.maySend(d("2026-12-17"), 48, d("2026-12-18")))
        assertTrue(Reminders.maySend(d("2026-12-18"), 47, d("2026-12-18")))
        assertFalse(Reminders.maySend(d("2026-12-18"), 48, d("2026-12-18")))
    }

    // ----- Arrival reminders at places -----

    @Test fun placeGeometryAndArrivalRule() {
        // One degree of latitude along a meridian is πR/180 = 111,195.1 m; due north is 0°, north-east rounds to NE.
        assertEquals(111_195.1, PlaceAlerts.distanceM(10.0, 20.0, 11.0, 20.0), 0.2)
        assertEquals(0.0, PlaceAlerts.bearingDeg(10.0, 20.0, 11.0, 20.0), 1e-9)
        assertEquals("NE", PlaceAlerts.compassPoint(44.0))
        assertEquals("N", PlaceAlerts.compassPoint(350.0))
        assertEquals(0.0, PlaceAlerts.distanceM(31.5, 74.3, 31.5, 74.3), 0.0)
        assertTrue(PlaceAlerts.usableFix(80.0, 50.0))
        assertFalse(PlaceAlerts.usableFix(300.0, 200.0))
        assertTrue(PlaceAlerts.initial(null).armed)
        assertFalse(PlaceAlerts.initial(PlaceZone.EDGE).armed)
        // A clock moved back does not block the next arrival for ever.
        assertTrue(PlaceAlerts.step(PlaceState(true, 5_000_000L), PlaceZone.INSIDE, 1_000L, 3_600_000L).second)
    }

    @Test fun placesAndArrivalLogAreKept() {
        val places = listOf(SavedPlace("Home", 31.4697, 74.2728, 150.0, "Geyser off"), SavedPlace("Bank", -33.5, 151.2, 300.0, ""))
        assertEquals(places, PlaceAlerts.decode(PlaceAlerts.encode(places)))
        assertEquals(emptyList<SavedPlace>(), PlaceAlerts.decode("damaged"))
        assertEquals(emptyList<SavedPlace>(), PlaceAlerts.decode(PlaceAlerts.encode(listOf(SavedPlace("Far", 95.0, 0.0, 150.0)))))
        val line = PlaceAlerts.logLine(at("2026-12-18T08:05"), "Home")
        assertEquals("2026-12-18 08:05, Home", line)
        assertEquals("a\nb\n$line", PlaceAlerts.addToLog("a\n\nb", line))
        assertEquals("b\n$line", PlaceAlerts.addToLog("a\nb", line, max = 2))
        assertTrue(PlaceAlerts.key(places[0]) != PlaceAlerts.key(places[0].copy(radiusM = 200.0)))
    }

    // ----- Quiet hours -----

    @Test fun quietRulesAreCheckedAndKept() {
        val rules = listOf(QuietHours.rule(ALL_WEEKDAYS, 1380, 420, QuietHours.PRIORITY, "Night"),
            QuietHours.rule(setOf(DayOfWeek.FRIDAY), 780, 870, QuietHours.TOTAL, "Jummah"))
        assertEquals(rules, QuietHours.decode(QuietHours.encode(rules)))
        assertEquals(emptyList<QuietRule>(), QuietHours.decode("x"))
        assertEquals(480, QuietHours.lengthMinutes(rules[0]))
        assertThrows(InputError::class.java) { QuietHours.rule(ALL_WEEKDAYS, 600, 600, QuietHours.ALARMS) }
        assertThrows(InputError::class.java) { QuietHours.rule(emptySet(), 600, 700, QuietHours.ALARMS) }
        assertEquals(QuietHours.ALARMS, QuietHours.parseLevel("Alarms  Only", "the mode"))
        val state = QuietState(QuietHours.FILTER_ALL, QuietHours.FILTER_PRIORITY, at("2026-12-21T07:00"))
        assertEquals(state, QuietHours.decodeState(QuietHours.encodeState(state)))
        assertEquals(QuietState(), QuietHours.decodeState(null))
        // Rules covering every minute of the week never change, so there is no next change and no end.
        val always = listOf(QuietHours.rule(ALL_WEEKDAYS, 0, 1439, QuietHours.TOTAL), QuietHours.rule(ALL_WEEKDAYS, 1439, 1, QuietHours.TOTAL))
        assertNull(QuietHours.nextChange(always, at("2026-12-18T12:00")))
        assertNull(QuietHours.quietUntil(always, at("2026-12-18T12:00")))
        assertEquals("Quiet hours are over: Do Not Disturb is back to how it was before.", QuietHours.changeMessage(0, null, switched = true))
    }

    private val ALL_WEEKDAYS = Reminders.ALL_DAYS
}
